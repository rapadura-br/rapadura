"""Repeated, changed and broken sources: P1-002, P1-008, P1-012 and the new year (AD-18, AD-28, AD-30, AD-31)."""

import hashlib
import io
import json
import os
from collections.abc import Callable
from datetime import UTC, datetime

import pyarrow.parquet as pq
import pytest
from rapadura_contracts.package import read_latest
from rapadura_contracts.storage import FileStorage, S3Storage, Storage, storage_from_uri

from rapadura_ingestion.__main__ import main
from rapadura_ingestion.sources.ceap import EXPECTED_HEADER, EXPENSE_MESSAGE, SOURCE_FILE_MESSAGE, UTF8_BOM
from tests.conftest import CeapSite, in_year

pytestmark = [pytest.mark.integration, pytest.mark.p1, pytest.mark.usefixtures("ceap_server")]

PREFIX = "ingestion/collections_ceap/v1"
FIRST = "20261218T030000Z-aaaa"

Events = list[dict[str, object]]
Job = Callable[..., tuple[int, Events]]


@pytest.fixture(params=["file", pytest.param("s3", marks=pytest.mark.s3)])
def storage(request: pytest.FixtureRequest) -> Storage:
    if request.param == "s3":
        request.getfixturevalue("s3_storage_uri")
        return storage_from_uri(os.environ["RAPADURA_STORAGE_URI"], request.getfixturevalue("s3_client"))
    return storage_from_uri(os.environ["RAPADURA_STORAGE_URI"])


@pytest.fixture
def job(storage: Storage, capsys: pytest.CaptureFixture[str]) -> Job:
    """Run the job at a moment; return the exit code and the logged events."""

    def run(suffix: str = "bbbb", at: tuple[int, int, int] = (2026, 12, 19), **kwargs: object) -> tuple[int, Events]:
        capsys.readouterr()
        moment = datetime(*at, 3, tzinfo=UTC)
        code = main(clock=lambda: moment, hex_source=lambda _size: suffix, storage=storage, **kwargs)  # type: ignore[arg-type]
        return code, [json.loads(line) for line in capsys.readouterr().out.splitlines()]

    return run


@pytest.fixture
def published(job: Job) -> str:
    """A first package, so that `_LATEST` has a value to keep."""
    code, events = job("aaaa", at=(2026, 12, 18))
    assert code == 0
    assert "package_written" in _names(events)
    assert "nothing_changed" not in _names(events)  # REQ-23
    return FIRST


def _delete(storage: Storage, key: str) -> None:
    """Storage has no delete on purpose (INV-8); a test removes an object the way an operator would."""
    if isinstance(storage, FileStorage):
        (storage.root / key).unlink()
    else:
        assert isinstance(storage, S3Storage)
        name = f"{storage.prefix}/{key}" if storage.prefix else key
        storage.client.delete_object(Bucket=storage.bucket, Key=name)


def _names(events: Events) -> list[object]:
    return [event["event"] for event in events]


def _snapshot(storage: Storage, prefix: str = "") -> dict[str, bytes]:
    return {key: storage.read(key) for key in storage.list(prefix)}


def _years(storage: Storage) -> list[int]:
    package = read_latest(storage, "ingestion", "collections_ceap")
    years: list[int] = package.read_table(SOURCE_FILE_MESSAGE).column("year").to_pylist()
    return years


def _with_value(csv: bytes, column: str, value: str) -> bytes:
    """Replace `column` in the first data row."""
    lines = csv.splitlines(keepends=True)
    ending = lines[1][len(lines[1].rstrip(b"\r\n")) :]
    fields = lines[1].rstrip(b"\r\n").split(b";")
    assert len(fields) == len(EXPECTED_HEADER)
    fields[EXPECTED_HEADER.index(column)] = f'"{value}"'.encode()
    return b"".join([lines[0], b";".join(fields) + ending, *lines[2:]])


def _with_header(csv: bytes, old: bytes, new: bytes) -> bytes:
    header, rest = csv.split(b"\n", 1)
    assert old in header
    return header.replace(old, new, 1) + b"\n" + rest


def test_a_repeated_run_writes_nothing(published: str, storage: Storage, job: Job) -> None:
    # The second run has its own clock and run id: a rewritten package could not go unnoticed
    before = _snapshot(storage)

    code, events = job("bbbb")

    assert code == 0
    assert "nothing_changed" in _names(events)
    assert "package_written" not in _names(events)
    assert _snapshot(storage) == before


def _reordered(csv: bytes) -> bytes:
    header, *rows = csv.splitlines(keepends=True)
    assert len(set(rows)) > 1
    return b"".join([header, *reversed(rows)])


def test_reordered_rows_are_not_a_change(published: str, storage: Storage, job: Job, ceap_site: CeapSite) -> None:
    # On 2026-12-22 the source served 2023 and 2024 with the same rows in another order (AD-25, AD-30)
    before = _snapshot(storage)
    for year in (2023, 2024):
        ceap_site.publish(year, _reordered(ceap_site.read(year)))

    code, events = job()

    assert (code, "nothing_changed" in _names(events)) == (0, True)
    assert [event["year"] for event in events if event["event"] == "raw_reused"] == [2026, 2023, 2024, 2025]
    assert _snapshot(storage) == before


def test_a_reordered_year_keeps_its_stored_file_when_another_year_changes(
    published: str, storage: Storage, job: Job, ceap_site: CeapSite
) -> None:
    def rows_of_2024() -> list[dict[str, object]]:
        table = read_latest(storage, "ingestion", "collections_ceap").read_table(EXPENSE_MESSAGE)
        return [row for row in table.to_pylist() if row["year"] == 2024]

    def origin_of_2024() -> dict[str, object]:
        table = read_latest(storage, "ingestion", "collections_ceap").read_table(SOURCE_FILE_MESSAGE)
        [row] = [row for row in table.to_pylist() if row["year"] == 2024]
        return row

    rows, origin, raw = rows_of_2024(), origin_of_2024(), storage.list("rapadura-raw")
    ceap_site.publish(2024, _reordered(ceap_site.read(2024)))
    ceap_site.publish(2026, _with_value(ceap_site.read(2026), "txtFornecedor", "OUTRO FORNECEDOR"))

    code, events = job()

    # Then `source_line` still points into the stored file, which was not stored again in its new order
    assert (code, "package_written" in _names(events)) == (0, True)
    assert rows_of_2024() == rows
    assert origin_of_2024() == {**origin, "fetched_at": "2026-12-19T03:00:00Z"}
    assert len(storage.list("rapadura-raw")) == len(raw) + 1


def test_a_package_without_content_hash_is_rewritten(published: str, storage: Storage, job: Job) -> None:
    # Given a package written before AD-30: its source_files has no content_sha256
    run = f"{PREFIX}/{published}"
    old = pq.read_table(io.BytesIO(storage.read(f"{run}/source_files.parquet"))).drop_columns(["content_sha256"])
    buffer = io.BytesIO()
    pq.write_table(old, buffer)
    manifest = json.loads(storage.read(f"{run}/_manifest.json"))
    [entry] = [entry for entry in manifest["files"] if entry["path"] == "source_files.parquet"]
    entry |= {"sha256": hashlib.sha256(buffer.getvalue()).hexdigest(), "sizeBytes": str(len(buffer.getvalue()))}
    storage.write(f"{run}/source_files.parquet", buffer.getvalue())
    storage.write(f"{run}/_manifest.json", json.dumps(manifest).encode())

    code, events = job()

    assert (code, "package_written" in _names(events)) == (0, True)
    rows = read_latest(storage, "ingestion", "collections_ceap").read_table(SOURCE_FILE_MESSAGE)
    assert None not in rows.column("content_sha256").to_pylist()
    assert set(rows.column("first_seen_run_id").to_pylist()) == {FIRST}


def test_a_changed_year_writes_a_new_run_and_keeps_the_old_one(
    published: str, storage: Storage, job: Job, ceap_site: CeapSite
) -> None:
    before = _snapshot(storage)
    ceap_site.publish(2026, _with_value(ceap_site.read(2026), "txtFornecedor", "OUTRO FORNECEDOR"))

    code, events = job("bbbb")

    assert (code, "package_written" in _names(events)) == (0, True)
    after = _snapshot(storage)
    latest = f"{PREFIX}/_LATEST"
    assert after[latest] == b"20261219T030000Z-bbbb"
    assert {key: after[key] for key in before if key != latest} == {k: v for k, v in before.items() if k != latest}
    # Only the new 2026 file starts at the new run
    rows = read_latest(storage, "ingestion", "collections_ceap").read_table(SOURCE_FILE_MESSAGE).to_pylist()
    first_seen = {row["year"]: row["first_seen_run_id"] for row in rows}
    assert first_seen == {2023: FIRST, 2024: FIRST, 2025: FIRST, 2026: "20261219T030000Z-bbbb"}


def test_a_reverted_file_starts_a_new_sequence(published: str, storage: Storage, job: Job, ceap_site: CeapSite) -> None:
    # A -> B -> A: `first_seen_run_id` is the first run of the current unbroken sequence
    original = ceap_site.read(2026)
    ceap_site.publish(2026, _with_value(original, "txtFornecedor", "OUTRO FORNECEDOR"))
    assert job("bbbb")[0] == 0
    ceap_site.publish(2026, original)

    code, _ = job("cccc", at=(2026, 12, 20))

    assert code == 0
    rows = read_latest(storage, "ingestion", "collections_ceap").read_table(SOURCE_FILE_MESSAGE).to_pylist()
    first_seen = {row["year"]: row["first_seen_run_id"] for row in rows}
    assert first_seen == {2023: FIRST, 2024: FIRST, 2025: FIRST, 2026: "20261220T030000Z-cccc"}


def test_a_reused_run_id_keeps_the_published_run(
    published: str, storage: Storage, job: Job, ceap_site: CeapSite
) -> None:
    before = _snapshot(storage, PREFIX)
    ceap_site.publish(2026, _with_value(ceap_site.read(2026), "txtFornecedor", "OUTRO FORNECEDOR"))

    code, events = job("aaaa", at=(2026, 12, 18))  # same second and same suffix as `published`

    assert (code, events[-1]["event"], events[-1]["error_type"]) == (1, "run_failed", "RunExistsError")
    assert _snapshot(storage, PREFIX) == before


def _latin1(csv: bytes) -> bytes:
    """Keep the BOM, so the file fails on its encoding and not on the missing BOM."""
    return UTF8_BOM + _with_value(csv, "txtFornecedor", "PÃO")[len(UTF8_BOM) :].decode().encode("latin-1", "replace")


@pytest.mark.parametrize(
    ("change", "column", "error"),
    [
        pytest.param(lambda csv: _with_header(csv, b'"sgUF";', b""), "sgUF", "no column", id="missing-column"),
        pytest.param(
            lambda csv: _with_header(csv, b'"sgUF";', b'"sgUF";"nova";'), "nova", "unexpected", id="added-column"
        ),
        pytest.param(lambda csv: csv.removeprefix(UTF8_BOM), None, "BOM", id="no-bom"),
        pytest.param(_latin1, None, "not valid UTF-8", id="latin-1"),
        *(
            pytest.param(lambda csv, v=value: _with_value(csv, "vlrLiquido", v), "vlrLiquido", "vlrLiquido", id=name)
            for name, value in [("comma", "1,50"), ("thousands", "1.234,56"), ("three-places", "1.505"), ("empty", "")]
        ),
        pytest.param(lambda csv: _with_header(csv, b'"sgUF"', b"sgUF"), None, "quotes", id="unquoted-field"),
    ],
)
def test_another_format_is_a_schema_mismatch(
    published: str,
    storage: Storage,
    job: Job,
    ceap_site: CeapSite,
    change: Callable[[bytes], bytes],
    column: str | None,
    error: str,
) -> None:
    before = _snapshot(storage, PREFIX)
    changed = change(ceap_site.read(2025))
    ceap_site.publish(2025, changed)

    code, events = job()

    assert code == 1
    last = events[-1]
    assert (last["level"], last["event"], last["year"], last["column"]) == ("error", "schema_mismatch", 2025, column)
    assert error in str(last["error"])
    assert "run_failed" not in _names(events)
    assert _snapshot(storage, PREFIX) == before
    # The file in the new format is kept for study (AD-25)
    assert storage.read(f"rapadura-raw/ceap/{hashlib.sha256(changed).hexdigest()}.csv") == changed


def test_a_download_that_is_not_a_zip_names_the_year(job: Job, ceap_site: CeapSite) -> None:
    (ceap_site.root / "Ano-2024.csv.zip").write_bytes(b"<html>maintenance</html>")
    code, events = job()
    assert (code, events[-1]["event"], events[-1]["year"]) == (1, "schema_mismatch", 2024)


@pytest.mark.parametrize("year", [2024, 2026])
def test_http_500_on_empty_storage_is_download_failed(
    storage: Storage, job: Job, ceap_site: CeapSite, year: int
) -> None:
    ceap_site.failures[year] = 500

    code, events = job()

    assert code == 1
    assert (events[-1]["event"], events[-1]["year"], events[-1]["status"]) == ("download_failed", year, 500)
    assert "run_failed" not in _names(events)
    assert storage.list(PREFIX) == []


def test_http_500_after_a_package_keeps_it(published: str, storage: Storage, job: Job, ceap_site: CeapSite) -> None:
    before = _snapshot(storage, PREFIX)
    ceap_site.failures[2024] = 500
    code, events = job()
    assert (code, events[-1]["event"]) == (1, "download_failed")
    assert _snapshot(storage, PREFIX) == before


def test_a_server_error_is_tried_three_times_before_the_run_fails(job: Job, ceap_site: CeapSite) -> None:
    ceap_site.failures[2024] = 503

    code, events = job()

    retries = [event for event in events if event["event"] == "download_retry"]
    assert code == 1
    assert [(event["level"], event["attempt"], event["status"]) for event in retries] == [
        ("warning", 1, 503),
        ("warning", 2, 503),
    ]
    assert str(retries[0]["url"]).endswith("/Ano-2024.csv.zip")
    assert (events[-1]["event"], events[-1]["year"], events[-1]["status"]) == ("download_failed", 2024, 503)


def test_a_missing_file_is_not_tried_again(job: Job, ceap_site: CeapSite) -> None:
    ceap_site.failures[2024] = 404
    code, events = job()
    assert (code, events[-1]["event"], events[-1]["status"]) == (1, "download_failed", 404)
    assert "download_retry" not in _names(events)


def test_a_network_failure_is_download_failed(storage: Storage, job: Job, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAPADURA_CEAP_BASE_URL", "http://127.0.0.1:1")  # nothing listens on port 1
    code, events = job()
    assert (code, events[-1]["event"], events[-1]["year"]) == (1, "download_failed", 2026)
    assert events[-1]["status"] is None
    assert storage.list(PREFIX) == []


def test_a_network_failure_after_a_package_keeps_it(
    published: str, storage: Storage, job: Job, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = _snapshot(storage)
    monkeypatch.setenv("RAPADURA_CEAP_BASE_URL", "http://127.0.0.1:1")
    code, events = job()
    assert (code, events[-1]["event"]) == (1, "download_failed")
    assert _snapshot(storage) == before


@pytest.mark.parametrize("source_changed", [True, False])
def test_damaged_raw_bytes_stop_the_run(
    published: str, storage: Storage, job: Job, ceap_site: CeapSite, source_changed: bool
) -> None:
    # Given a raw object of 2023 that still parses but lost its original bytes, with or without a new 2026 file
    good = ceap_site.read(2023)
    key = f"rapadura-raw/ceap/{hashlib.sha256(good).hexdigest()}.csv"
    storage.write(key, _with_value(good, "vlrLiquido", "1"))
    if source_changed:
        ceap_site.publish(2026, _with_value(ceap_site.read(2026), "txtFornecedor", "OUTRO FORNECEDOR"))
    before = _snapshot(storage, PREFIX)

    code, events = job()

    assert (code, events[-1]["event"], events[-1]["error_type"]) == (1, "run_failed", "RawIntegrityError")
    assert key in str(events[-1]["error"])
    assert _snapshot(storage, PREFIX) == before


def test_a_missing_raw_file_comes_back_from_the_source(
    published: str, storage: Storage, job: Job, ceap_site: CeapSite
) -> None:
    # The documented repair: delete a damaged raw object; the next run stores it again from the source
    key = f"rapadura-raw/ceap/{hashlib.sha256(ceap_site.read(2023)).hexdigest()}.csv"
    good = storage.read(key)
    _delete(storage, key)

    code, events = job()

    assert (code, "nothing_changed" in _names(events)) == (0, True)
    assert [event["year"] for event in events if event["event"] == "raw_restored"] == [2023]
    assert storage.read(key) == good


def test_a_missing_raw_file_with_other_bytes_at_the_source_stops_the_run(
    published: str, storage: Storage, job: Job, ceap_site: CeapSite
) -> None:
    # Same rows in another order: the stored order cannot be rebuilt, so the run asks for the backup
    original = ceap_site.read(2023)
    key = f"rapadura-raw/ceap/{hashlib.sha256(original).hexdigest()}.csv"
    _delete(storage, key)
    ceap_site.publish(2023, _reordered(original))
    before = _snapshot(storage)

    code, events = job()

    assert (code, events[-1]["event"], events[-1]["error_type"]) == (1, "run_failed", "RawIntegrityError")
    assert "backup" in str(events[-1]["error"])
    assert _snapshot(storage) == before


def test_a_damaged_previous_package_stops_the_run(published: str, storage: Storage, job: Job) -> None:
    storage.write(f"{PREFIX}/{published}/expenses.parquet", b"damaged")
    before = _snapshot(storage)

    code, events = job()

    assert (code, events[-1]["event"], events[-1]["error_type"]) == (1, "run_failed", "PackageIntegrityError")
    assert _snapshot(storage) == before


@pytest.mark.parametrize("message", [EXPENSE_MESSAGE, SOURCE_FILE_MESSAGE])
def test_a_previous_package_without_a_required_file_stops_the_run(
    published: str, storage: Storage, job: Job, message: str
) -> None:
    key = f"{PREFIX}/{published}/_manifest.json"
    manifest = json.loads(storage.read(key))
    manifest["files"] = [entry for entry in manifest["files"] if entry["message"] != message]
    storage.write(key, json.dumps(manifest).encode())
    before = _snapshot(storage)

    code, events = job()

    assert (code, events[-1]["event"], events[-1]["error_type"]) == (1, "run_failed", "PackageIntegrityError")
    assert message in str(events[-1]["error"])
    assert _snapshot(storage) == before


def test_an_unpublished_new_year_keeps_the_last_four_years(published: str, storage: Storage, job: Job) -> None:
    before = _snapshot(storage)

    code, events = job(at=(2027, 1, 1))

    assert code == 0
    [warning] = [event for event in events if event["event"] == "year_not_published"]
    assert (warning["level"], warning["year"]) == ("warning", 2027)
    assert "nothing_changed" in _names(events)
    assert _snapshot(storage) == before


def test_an_old_year_that_changes_in_january_is_still_collected(
    published: str, storage: Storage, job: Job, ceap_site: CeapSite
) -> None:
    ceap_site.publish(2026, _with_value(ceap_site.read(2026), "txtFornecedor", "OUTRO FORNECEDOR"))

    code, events = job(at=(2027, 1, 2))

    assert (code, "package_written" in _names(events)) == (0, True)
    assert _years(storage) == [2023, 2024, 2025, 2026]


def test_the_new_year_enters_the_window_once_published(
    published: str, storage: Storage, job: Job, ceap_site: CeapSite
) -> None:
    ceap_site.publish(2027, in_year(ceap_site.read(2026), 2027))

    code, events = job(at=(2027, 2, 1))

    assert code == 0
    assert "year_not_published" not in _names(events)
    assert _years(storage) == [2024, 2025, 2026, 2027]

    # A published year that disappears is a failure, not a new year
    ceap_site.withdraw(2027)
    before = _snapshot(storage)
    code, events = job("cccc", at=(2027, 3, 1))
    assert (code, events[-1]["event"], events[-1]["year"]) == (1, "download_failed", 2027)
    assert _snapshot(storage) == before


@pytest.mark.parametrize(
    ("at", "failures", "year"),
    [
        pytest.param((2027, 4, 1), {}, 2027, id="missing-after-march"),
        pytest.param((2027, 1, 1), {2027: 500}, 2027, id="server-error"),
        pytest.param((2027, 1, 1), {2024: 404}, 2024, id="older-year"),
        pytest.param((2027, 1, 1), {2026: 404}, 2026, id="two-years-missing"),
    ],
)
def test_other_missing_files_are_not_tolerated(
    published: str,
    storage: Storage,
    job: Job,
    ceap_site: CeapSite,
    at: tuple[int, int, int],
    failures: dict[int, int],
    year: int,
) -> None:
    before = _snapshot(storage)
    ceap_site.failures.update(failures)

    code, events = job(at=at)

    assert (code, events[-1]["event"], events[-1]["year"]) == (1, "download_failed", year)
    assert _snapshot(storage) == before


def test_march_still_tolerates_the_missing_year(published: str, job: Job) -> None:
    code, events = job(at=(2027, 3, 31))
    assert (code, "year_not_published" in _names(events)) == (0, True)
