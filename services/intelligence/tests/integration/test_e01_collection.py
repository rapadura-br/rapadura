"""Audit publication against collections built by the isolated E01 CLI."""

import hashlib
import json
import os
import random
import shutil
import subprocess
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, call

import pytest
from rapadura_contracts.package import Package, read_latest
from rapadura_contracts.storage import FileStorage
from rapadura_testing.documents import supplier_document_cases

from rapadura_intelligence import build

from .test_publication import inspect_publication

pytestmark = [pytest.mark.integration, pytest.mark.p0]

INVALID = "012.345.670/0019-6"
SOURCE_CODE = "000.000.000/0001-0"
VALID = "085.324.290/0013-1"
OUTPUT = "intelligence/publication/v1"
RULE = "ceap_invalid_supplier_document"
Collect = Callable[[bool, bool, bool], Package]


@pytest.fixture
def masked(rng: random.Random) -> str:
    return next(case.document for case in supplier_document_cases(rng) if case.case_id == "masked-cpf")


@pytest.fixture
def store(tmp_path: Path) -> FileStorage:
    """Keep the shared observer on the same local root as the producer."""
    return FileStorage(tmp_path / "storage")


@pytest.fixture
def collect(
    ceap_fixture_dir: Path,
    store: FileStorage,
    storage_uri: str,
    fixed_clock: Callable[[], datetime],
    hex_source: Callable[[int], str],
    masked: str,
) -> Collect:
    uv = shutil.which("uv")
    assert uv
    # Exclude the active Python environment, credentials and any local RAPADURA_* settings.
    env = {key: os.environ[key] for key in ("HOME", "PATH", "TMPDIR", "UV_CACHE_DIR") if key in os.environ}
    env["RAPADURA_STORAGE_URI"] = storage_uri

    def produce(duplicates: bool, negative: bool, nullable: bool) -> Package:
        args = [uv, "run", "--offline", "--no-sync", "--no-env-file", "python", "-I"]
        args.append(str(ceap_fixture_dir / "build_collection.py"))
        args.extend([fixed_clock().replace(year=2024).isoformat(), hex_source(4), masked])
        if duplicates:
            args.append("--duplicates")
        if negative:
            args.append("--negative")
        if nullable:
            args.append("--nullable")
        subprocess.run(  # noqa: S603 - local adapter with deterministic arguments
            args, cwd=ceap_fixture_dir.parents[1] / "services/ingestion", env=env, check=True
        )
        return read_latest(store, "ingestion", "collections_ceap")

    return produce


def check_privacy(logs: str, masked: str, *outputs: object) -> None:
    text = logs + repr(outputs)
    for document in (VALID, INVALID, SOURCE_CODE, masked):
        assert document not in text
        if document != masked:
            assert "".join(filter(str.isdigit, document)) not in text


def audit(package: Package, duplicates: bool, negative: bool, nullable: bool, masked: str, logs: str) -> dict[str, str]:
    store = package.storage
    run, politicians, findings = inspect_publication(store)
    manifest = json.loads(store.read(f"{OUTPUT}/{run}/_manifest.json"))
    assert manifest["inputs"][0]["runId"] == package.run_id
    check_privacy(logs, masked, manifest, politicians, findings)

    expenses = package.read_table(build.EXPENSE).to_pylist()
    sources = package.read_table(build.SOURCE_FILE).to_pylist()
    # Verify the controls reached the rule with the attributes that make each exclusion meaningful.
    registrations = ["001", "001"] if duplicates else ["001", "002", "001"]
    assert sorted((x["deputy_registration_id"], x["supplier_document"]) for x in expenses) == sorted(
        [("", INVALID), ("003", VALID), ("004", masked), ("005", SOURCE_CODE), *((r, INVALID) for r in registrations)]
    )
    eligible = [x for x in expenses if x["supplier_document"] == INVALID and x["deputy_registration_id"]]
    assert len({x["record_key"] for x in eligible}) == len(registrations)
    # Same source document on every eligible line, so only the opaque key tells them apart.
    assert {x["document_id"] for x in eligible} == {"700"}
    if duplicates:
        left, right = eligible
        assert left["source_line"] != right["source_line"]
        assert {k for k in left if left[k] != right[k]} == {"record_key", "source_line"}

    expected = (
        {(2024, 1): "001", (2024, 2): "001"} if duplicates else {(2023, 3): "001", (2024, 1): "002", (2024, 2): "001"}
    )
    # Every registration of the collection, with or without a finding. The fixture has no party.
    assert sorted(politicians) == [
        (f"camara:{registration}", f"Fixture Deputy {registration}", None, "NA")
        for registration in sorted({"003", "004", "005", *registrations})
    ]
    assert len(findings) == len(expected)
    ids = {}
    for finding_id, politician, rule, version, severity, evidence, basis, rereview, link in findings:
        assert link is None
        assert (rule, version, severity, basis, rereview) == (RULE, 2, "LOW", "DIRECT_ID", False)
        [reference] = evidence
        assert reference["dataset"] == "collections_ceap"
        key = reference["record_key"]
        [expense] = [row for row in expenses if row["record_key"] == key and row["raw_key"] == reference["raw_key"]]
        [source] = [row for row in sources if row["raw_key"] == reference["raw_key"]]
        year = expense["year"]
        assert source["year"] == year
        assert source["source_url"] == f"https://fixture.invalid/cotas/Ano-{year}.csv.zip"
        registration = expected.pop((year, expense["source_line"]))
        assert expense["deputy_registration_id"] == registration
        assert politician == f"camara:{registration}"
        assert reference["issue_date"] == expense["issue_date"]
        assert reference["document_value_cents"] == expense["document_value_cents"]
        assert reference["document_url"] is None
        assert (reference["supplier_is_individual"], reference["supplier_name"]) == (False, "Fixture Supplier")
        cents = 7825 if year == 2023 else 32820
        assert expense["net_value_cents"] == (-cents if negative else cents)
        assert (expense["legislature_year"], expense["legislature_code"]) == ((None, None) if nullable else (2023, 57))
        # AD-19 oracle over the opaque key, independent of dbt and the producer's key algorithm.
        assert finding_id == hashlib.sha256(f"{RULE}|{politician}|{key}".encode()).hexdigest()
        ids[key] = finding_id
    assert not expected
    assert len(set(ids.values())) == len(ids)
    return ids


@pytest.mark.parametrize(("duplicates", "nullable"), [(False, False), (False, True), (True, False)])
def test_e01_reconstruction(
    collect: Collect,
    run_job: Callable[[], int],
    observer: Mock,
    capfd: pytest.CaptureFixture[str],
    masked: str,
    duplicates: bool,
    nullable: bool,
) -> None:
    runs = set()
    vectors = []
    for negative, missing in [(False, nullable), (True, not nullable)]:
        package = collect(duplicates, negative, missing)
        runs.add(package.run_id)
        observer.reset_mock()
        assert run_job() == 0
        assert observer.read.call_args_list.count(call(f"{package.prefix}/_LATEST")) == 1
        assert all(not access.args[0].startswith("rapadura-raw") for access in observer.method_calls)
        logs = capfd.readouterr()
        vectors.append(audit(package, duplicates, negative, missing, masked, logs.out + logs.err))
    assert len(runs) == 2
    assert vectors[0] == vectors[1]

    # An unchanged replay must still detect a byte-only change to the pinned input manifest.
    observer.reset_mock()
    assert run_job() == 0
    replay = capfd.readouterr()
    assert json.loads(replay.out.splitlines()[-1])["unchanged"] is True
    key = f"{package.prefix}/{package.run_id}/_manifest.json"
    original = package.storage.read(key)
    package.storage.write(key, b" " + original)
    assert run_job() == 1
    package.storage.write(key, original)
    failed = capfd.readouterr()
    assert json.loads(failed.out.splitlines()[-1])["stage"] == "read_publication"
    check_privacy(replay.out + replay.err + failed.out + failed.err, masked)
    observer.write.assert_not_called()
    observer.put_if_absent.assert_not_called()
    assert all(not access.args[0].startswith("rapadura-raw") for access in observer.method_calls)


@pytest.mark.parametrize("file", ["expenses.parquet", "source_files.parquet"])
@pytest.mark.parametrize("damage", ["missing", "changed"])
def test_e01_corruption(
    store: FileStorage,
    collect: Collect,
    run_job: Callable[[], int],
    observer: Mock,
    capfd: pytest.CaptureFixture[str],
    masked: str,
    file: str,
    damage: str,
) -> None:
    package = collect(False, False, False)
    key = f"{package.prefix}/{package.run_id}/{file}"
    if damage == "missing":
        (store.root / key).unlink()
    else:
        data = bytearray(store.read(key))
        data[len(data) // 2] ^= 1
        store.write(key, bytes(data))

    assert run_job() == 1
    logs = capfd.readouterr()
    check_privacy(logs.out + logs.err, masked)
    event = json.loads(logs.out.splitlines()[-1])
    assert (event["event"], event["stage"]) == ("run_failed", "read_collection")
    observer.write.assert_not_called()
    observer.put_if_absent.assert_not_called()
    assert store.list(OUTPUT) == []
    assert all(not access.args[0].startswith("rapadura-raw") for access in observer.method_calls)
