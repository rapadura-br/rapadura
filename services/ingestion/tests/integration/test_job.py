"""The whole job against `fixtures/ceap/` over local HTTP: package, raw, contract (P0-003), origin (P1-012), logs."""

import csv
import hashlib
import io
import json
import os
import subprocess
import sys
import zipfile
from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pyarrow.parquet as pq
import pytest
from rapadura_contracts.package import read_latest
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import Storage, storage_from_uri

from rapadura_ingestion.__main__ import main
from rapadura_ingestion.sources.ceap import EXPENSE_MESSAGE, SOURCE_FILE_MESSAGE

pytestmark = pytest.mark.integration

YEARS = [2023, 2024, 2025, 2026]
PREFIX = "ingestion/collections_ceap/v1"

Clock = Callable[[], datetime]
HexSource = Callable[[int], str]


@pytest.fixture(params=["file", pytest.param("s3", marks=pytest.mark.s3)])
def storage(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Storage:
    """The storage `main()` resolves by itself from the environment, on both backends."""
    if request.param == "s3":
        request.getfixturevalue("s3_storage_uri")
        monkeypatch.setenv("AWS_ENDPOINT_URL_S3", os.environ["RAPADURA_TEST_S3_ENDPOINT"])
        monkeypatch.setenv("AWS_ACCESS_KEY_ID", os.environ.get("RAPADURA_TEST_S3_ACCESS_KEY", "rapadura-test"))
        monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", os.environ.get("RAPADURA_TEST_S3_SECRET_KEY", "rapadura-test-only"))
        monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    return storage_from_uri(os.environ["RAPADURA_STORAGE_URI"])


@pytest.fixture
def finished_run(ceap_server: str, storage: Storage, fixed_clock: Clock, hex_source: HexSource) -> Storage:
    assert main(clock=fixed_clock, hex_source=hex_source) == 0
    return storage


def _source_rows(fixture_dir: Path, year: int) -> list[dict[str, str]]:
    text = (fixture_dir / f"Ano-{year}.csv").read_text(encoding="utf-8-sig")
    return list(csv.DictReader(io.StringIO(text), delimiter=";"))


@pytest.mark.p0
def test_run_leaves_a_complete_package_behind_latest(finished_run: Storage) -> None:
    run_id = finished_run.read(f"{PREFIX}/_LATEST").decode()
    assert run_id.startswith("20261218T030000Z-")
    assert finished_run.list(PREFIX) == sorted(
        [
            f"{PREFIX}/_LATEST",
            f"{PREFIX}/{run_id}/_manifest.json",
            f"{PREFIX}/{run_id}/expenses.parquet",
            f"{PREFIX}/{run_id}/source_files.parquet",
        ]
    )
    manifest = json.loads(finished_run.read(f"{PREFIX}/{run_id}/_manifest.json"))
    assert manifest["runId"] == run_id
    assert [entry["path"] for entry in manifest["files"]] == ["expenses.parquet", "source_files.parquet"]
    for entry in manifest["files"]:
        stored = finished_run.read(f"{PREFIX}/{run_id}/{entry['path']}")
        assert entry["sha256"] == hashlib.sha256(stored).hexdigest()
        assert int(entry["sizeBytes"]) == len(stored)
        assert int(entry["rowCount"]) == pq.read_metadata(io.BytesIO(stored)).num_rows


@pytest.mark.contract
@pytest.mark.p0
@pytest.mark.parametrize("message", [EXPENSE_MESSAGE, SOURCE_FILE_MESSAGE])
def test_written_parquet_has_the_contract_schema(finished_run: Storage, message: str) -> None:
    # P0-003: read the schema back from the stored file, not from the table the job held in memory
    package = read_latest(finished_run, "ingestion", "collections_ceap")
    schema = package.read_table(message).schema
    assert schema.equals(arrow_schema(message)), schema
    assert not {"cpf", "txtPassageiro"} & set(schema.names)


@pytest.mark.p0
def test_no_personal_data_value_reaches_the_expenses(finished_run: Storage, ceap_fixture_dir: Path) -> None:
    rows = [row for year in YEARS for row in _source_rows(ceap_fixture_dir, year)]
    private = {row[column] for row in rows for column in ("cpf", "txtPassageiro")} - {""}
    expenses = read_latest(finished_run, "ingestion", "collections_ceap").read_table(EXPENSE_MESSAGE)
    published = {value for column in expenses.to_pydict().values() for value in column}
    assert private
    assert private.isdisjoint(published)


@pytest.mark.p1
def test_source_files_list_every_origin_and_raw_keeps_the_csv(
    finished_run: Storage, ceap_server: str, ceap_fixture_dir: Path
) -> None:
    package = read_latest(finished_run, "ingestion", "collections_ceap")
    rows = package.read_table(SOURCE_FILE_MESSAGE).to_pylist()
    assert [row["year"] for row in rows] == YEARS
    for row in rows:
        original = (ceap_fixture_dir / f"Ano-{row['year']}.csv").read_bytes()
        sha256 = hashlib.sha256(original).hexdigest()
        assert row == {
            "year": row["year"],
            "source_url": f"{ceap_server}/Ano-{row['year']}.csv.zip",
            "raw_key": f"rapadura-raw/ceap/{sha256}.csv",
            "sha256": sha256,
            "size_bytes": len(original),
            "row_count": len(_source_rows(ceap_fixture_dir, row["year"])),
            "fetched_at": "2026-12-18T03:00:00Z",
            "first_seen_run_id": package.run_id,
        }
        assert finished_run.read(row["raw_key"]) == original


@pytest.mark.p1
@pytest.mark.parametrize("year", YEARS)
def test_net_value_total_matches_the_source(finished_run: Storage, ceap_fixture_dir: Path, year: int) -> None:
    expenses = read_latest(finished_run, "ingestion", "collections_ceap").read_table(EXPENSE_MESSAGE).to_pylist()
    expected = sum(Decimal(row["vlrLiquido"]) for row in _source_rows(ceap_fixture_dir, year))
    assert sum(row["net_value_cents"] for row in expenses if row["year"] == year) == expected * 100


@pytest.mark.p1
def test_a_second_run_keeps_the_raw_files_and_their_first_run(finished_run: Storage, fixed_clock: Clock) -> None:
    first = finished_run.read(f"{PREFIX}/_LATEST").decode()
    raw_before = {key: finished_run.read(key) for key in finished_run.list("rapadura-raw")}

    assert main(clock=fixed_clock, hex_source=lambda _size: "ffff") == 0

    latest = read_latest(finished_run, "ingestion", "collections_ceap")
    assert latest.run_id == "20261218T030000Z-ffff"
    assert {key: finished_run.read(key) for key in finished_run.list("rapadura-raw")} == raw_before
    assert set(latest.read_table(SOURCE_FILE_MESSAGE).column("first_seen_run_id").to_pylist()) == {first}


@pytest.mark.p3
def test_every_stdout_line_is_json_with_the_run_id(
    ceap_server: str, storage_uri: str, fixed_clock: Clock, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(clock=fixed_clock, hex_source=lambda _size: "a1b2") == 0

    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert events[0]["event"] == "run_started"
    assert events[-1]["event"] == "run_finished"
    assert [event["year"] for event in events if event["event"] == "raw_stored"] == YEARS
    for event in events:
        assert {"ts", "level", "service", "run_id", "event"} <= event.keys()
        assert event["service"] == "ingestion"
        assert event["run_id"] == "20261218T030000Z-a1b2"


@pytest.mark.p1
def test_a_failed_run_exits_1_with_a_json_log_and_no_latest(
    ceap_server: str,
    storage_uri: str,
    fixed_clock: Clock,
    hex_source: HexSource,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Given a fifth year the server does not have
    monkeypatch.setenv("RAPADURA_CEAP_YEARS", "5")

    assert main(clock=fixed_clock, hex_source=hex_source) == 1

    last = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert (last["level"], last["event"], last["error_type"]) == ("error", "run_failed", "DownloadError")
    assert not storage_from_uri(storage_uri).exists(f"{PREFIX}/_LATEST")


@pytest.mark.p1
def test_raw_and_first_run_survive_a_failed_run(
    ceap_server: str, storage: Storage, fixed_clock: Clock, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Given a run that stores 2023 to 2025 and then finds a bad money value in 2026
    archive = tmp_path / "site" / "Ano-2026.csv.zip"
    good = archive.read_bytes()
    with zipfile.ZipFile(archive) as bundle:
        text = bundle.read("Ano-2026.csv")
    lines = text.splitlines(keepends=True)
    fields = lines[1].split(b";")
    fields[19] = b'"1,50"'  # vlrLiquido
    broken = b"".join([lines[0], b";".join(fields), *lines[2:]])
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("Ano-2026.csv", broken)
    assert main(clock=fixed_clock, hex_source=lambda _size: "aaaa") == 1

    # Then the file that failed is kept as evidence and nothing is published
    assert storage.read(f"rapadura-raw/ceap/{hashlib.sha256(broken).hexdigest()}.csv") == broken
    assert not storage.exists(f"{PREFIX}/_LATEST")

    # When the source is healthy again
    archive.write_bytes(good)
    assert main(clock=fixed_clock, hex_source=lambda _size: "bbbb") == 0

    # Then every raw key names the first run that published it, never an empty value
    rows = read_latest(storage, "ingestion", "collections_ceap").read_table(SOURCE_FILE_MESSAGE)
    assert set(rows.column("first_seen_run_id").to_pylist()) == {"20261218T030000Z-bbbb"}


@pytest.mark.p1
@pytest.mark.parametrize(("years", "exit_code"), [("1", 0), ("0", 1)])
def test_module_entry_point_returns_the_exit_code(
    any_year_server: str, storage_uri: str, monkeypatch: pytest.MonkeyPatch, years: str, exit_code: int
) -> None:
    # The real clock and hex source run here, so the server answers any year with the 2026 fixture
    monkeypatch.setenv("RAPADURA_CEAP_YEARS", years)

    done = subprocess.run([sys.executable, "-m", "rapadura_ingestion"], capture_output=True, text=True, timeout=60)

    assert done.returncode == exit_code, done.stdout + done.stderr
    run_id = json.loads(done.stdout.splitlines()[-1])["run_id"]
    storage = storage_from_uri(storage_uri)
    if exit_code == 0:
        assert read_latest(storage, "ingestion", "collections_ceap").run_id == run_id
    else:
        assert not storage.exists(f"{PREFIX}/_LATEST")
