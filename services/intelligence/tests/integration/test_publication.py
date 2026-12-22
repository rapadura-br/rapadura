"""Consumer-side checks on the actual files, independent of the producer and collection factory."""

import hashlib
import json
import shutil
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from rapadura_contracts.package import Package
from rapadura_contracts.schema import arrow_schema, message_descriptor
from rapadura_contracts.storage import FileStorage

from rapadura_intelligence import build, job

pytestmark = [pytest.mark.integration, pytest.mark.p0]

POLITICIAN = "rapadura.publication.v1.Politician"
INDICIO = "rapadura.publication.v1.Indicio"


def inspect_publication(root: Path) -> tuple[str, list[tuple], list[tuple]]:
    """Discover the run, its pinned source and every cited row from the storage root alone."""
    prefix = root / "intelligence/publication/v1"
    run = prefix / (prefix / "_LATEST").read_text()
    manifest = json.loads((run / "_manifest.json").read_bytes())
    assert manifest["runId"] == run.name
    assert manifest["producer"] == "intelligence"
    assert manifest["dataset"] == "publication"
    assert manifest["schemaVersion"] == 1
    [source] = manifest["inputs"]
    assert (source["producer"], source["dataset"]) == ("ingestion", "collections_ceap")
    collection = root / source["producer"] / source["dataset"] / "v1" / source["runId"]
    original = (collection / "_manifest.json").read_bytes()
    assert source["manifestSha256"] == hashlib.sha256(original).hexdigest()

    assert {file["path"]: file["message"] for file in manifest["files"]} == {
        "politicians.parquet": POLITICIAN,
        "indicios.parquet": INDICIO,
    }
    with duckdb.connect() as db:
        for file in manifest["files"]:
            path = run / file["path"]
            assert hashlib.sha256(path.read_bytes()).hexdigest() == file["sha256"]
            assert pq.read_schema(path).equals(arrow_schema(file["message"]))
            db.read_parquet(path).create_view(path.stem)
        for file in json.loads(original)["files"]:
            db.read_parquet(collection / file["path"]).create_view(Path(file["path"]).stem)

        politicians = db.execute("select * from politicians").fetchall()
        findings = db.execute("select * from indicios").fetchall()
        # Each reference must resolve exactly once, even if another reference is missing.
        resolved = db.execute("""
            select i.id, e.record_key, count(x.record_key), count(f.raw_key), count(p.politician_id)
            from indicios i
            cross join unnest(i.evidence) as evidence(e)
            left join politicians p on p.politician_id = i.politician_id
            left join expenses x on x.record_key = e.record_key and x.raw_key = e.raw_key
                and 'camara:' || x.deputy_registration_id = i.politician_id
            left join source_files f on f.raw_key = x.raw_key
            group by i.id, e.record_key
        """).fetchall()
        assert len(resolved) == sum(len(row[5]) for row in findings)
        assert all(row[2:] == (1, 1, 1) for row in resolved)
    return run.name, politicians, findings


def test_publication_schema() -> None:
    def required(name: str, dtype: pa.DataType | None = None) -> pa.Field:
        return pa.field(name, dtype or pa.string(), nullable=False)

    evidence = pa.struct([required("dataset"), required("raw_key"), required("record_key")])
    assert arrow_schema(POLITICIAN) == pa.schema([required("politician_id")])
    assert arrow_schema(INDICIO) == pa.schema(
        [
            required("id"),
            required("politician_id"),
            required("rule_id"),
            required("rule_version", pa.int32()),
            required("severity"),
            required("evidence", pa.list_(required("item", evidence))),
            required("match_basis"),
            required("needs_rereview", pa.bool_()),
        ]
    )
    fields = message_descriptor(INDICIO).fields_by_name
    assert "LOW" in fields["severity"].enum_type.values_by_name
    assert {"DIRECT_ID", "SURNAME_ONLY"} <= set(fields["match_basis"].enum_type.values_by_name)


@pytest.mark.parametrize(("document", "expected"), [("00000000190", 1), ("00000000191", 0)])
def test_first_publication(
    document: str,
    expected: int,
    tmp_path: Path,
    collection: Callable[[str], Package],
    fixed_clock: Callable[[], datetime],
    hex_source: Callable[[int], str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    package = collection(document)
    root = tmp_path / "storage"
    reads = []
    writes = []
    read, write, put = FileStorage.read, FileStorage.write, FileStorage.put_if_absent

    def record_read(storage: FileStorage, key: str) -> bytes:
        reads.append(key)
        data = read(storage, key)
        if key == "ingestion/collections_ceap/v1/_LATEST":
            write(storage, key, b"changed-after-resolution")
        return data

    def record_put(storage: FileStorage, key: str, data: bytes) -> bool:
        writes.append(key)
        return put(storage, key, data)

    def record_write(storage: FileStorage, key: str, data: bytes) -> None:
        writes.append(key)
        write(storage, key, data)

    monkeypatch.setattr(FileStorage, "read", record_read)
    monkeypatch.setattr(FileStorage, "write", record_write)
    monkeypatch.setattr(FileStorage, "put_if_absent", record_put)
    assert job.main(clock=fixed_clock, hex_source=hex_source) == 0
    logs = capsys.readouterr()
    assert reads.count("ingestion/collections_ceap/v1/_LATEST") == 1
    assert all(key.startswith(f"{package.prefix}/") for key in reads)
    run_id, politicians, findings = inspect_publication(root)
    prefix = "intelligence/publication/v1"
    assert writes == [
        f"{prefix}/{run_id}/politicians.parquet",
        f"{prefix}/{run_id}/indicios.parquet",
        f"{prefix}/{run_id}/_manifest.json",
        f"{prefix}/_LATEST",
    ]
    assert politicians == [("camara:007",)] * expected
    assert (
        findings
        == [
            (
                "df4d13381b82b69ad328f7d50b324cc4f35cbc6f23ef22cd4b5060118d175bb5",
                "camara:007",
                "ceap_invalid_supplier_document",
                1,
                "LOW",
                [
                    {
                        "dataset": "collections_ceap",
                        "record_key": f"ceap:{'a' * 64}:1",
                        "raw_key": f"rapadura-raw/ceap/{'f' * 64}.csv",
                    }
                ],
                "DIRECT_ID",
                False,
            )
        ]
        * expected
    )

    assert not logs.err
    for private in ("Fixture Deputy", "Fixture Supplier", "Raw fixture description", document, "00000000190"):
        assert private not in logs.out
    events = [json.loads(line) for line in logs.out.splitlines()]
    assert [event["event"] for event in events] == ["run_started", "run_finished"]
    for event in events:
        assert event["ts"] == "2026-12-18T03:00:00Z"
        assert event["level"] == "info"
        assert event["service"] == "intelligence"
        assert event["run_id"] == run_id
    assert events[-1]["duration_ms"] >= 0


def test_injected_candidates_do_not_reach_either_parquet(
    tmp_path: Path,
    collection: Callable[[str], Package],
    fixed_clock: Callable[[], datetime],
    hex_source: Callable[[int], str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    collection("00000000190")
    assert job.main(clock=fixed_clock, hex_source=hex_source) == 0
    original_run, _, original_findings = inspect_publication(tmp_path / "storage")
    # Rebuild the same pinned input into a fresh destination, independent of replay policy.
    rebuilt = tmp_path / "rebuilt"
    shutil.copytree(tmp_path / "storage/ingestion", rebuilt / "ingestion")
    monkeypatch.setenv("RAPADURA_STORAGE_URI", rebuilt.as_uri())

    # Inject at the rule boundary in a private project without changing the eligibility filters.
    project = tmp_path / "dbt"
    for folder in ("models", "macros", "tests"):
        shutil.copytree(build.PROJECT / folder, project / folder)
    for file in ("dbt_project.yml", "profiles.yml"):
        shutil.copyfile(build.PROJECT / file, project / file)
    (project / "models/injected.sql").write_text("""
        with direct as (select * from {{ ref('rule_ceap_invalid_supplier_document') }})
        select * from direct
        union all
        select * replace ('SURNAME_ONLY' as match_basis) from direct where politician_id is not null
        union all
        select * replace ([] as evidence) from direct where politician_id is not null
    """)
    refined = project / "models/refined/indicios.sql"
    sql = refined.read_text()
    assert "ref('rule_ceap_invalid_supplier_document')" in sql
    refined.write_text(sql.replace("ref('rule_ceap_invalid_supplier_document')", "ref('injected')"))
    monkeypatch.setattr(build, "PROJECT", project)
    assert job.main(clock=fixed_clock, hex_source=hex_source) == 0
    rebuilt_run, politicians, findings = inspect_publication(rebuilt)
    assert rebuilt_run != original_run
    assert findings == original_findings
    assert politicians == [("camara:007",)]
    [finding] = findings
    assert finding[6] == "DIRECT_ID"
    assert len(finding[5]) == 1


@pytest.mark.p1
def test_a_failing_build_publishes_nothing_and_logs_no_row(
    tmp_path: Path,
    collection: Callable[[str], Package],
    fixed_clock: Callable[[], datetime],
    hex_source: Callable[[int], str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    document = "00000000190"
    collection(document)
    # A data test that fails and returns the supplier document as its failing row.
    project = tmp_path / "dbt"
    shutil.copytree(build.PROJECT, project, ignore=shutil.ignore_patterns("target", "logs"))
    (project / "tests/leaks_document.sql").write_text("select supplier_document from {{ ref('int_ceap_expenses') }}")
    monkeypatch.setattr(build, "PROJECT", project)

    assert job.main(clock=fixed_clock, hex_source=hex_source) == 1

    logs = capsys.readouterr()
    assert not logs.err
    assert document not in logs.out
    events = [json.loads(line) for line in logs.out.splitlines()]
    assert [(event["event"], event.get("stage")) for event in events] == [
        ("run_started", None),
        ("run_failed", "build"),
    ]
    assert not list((tmp_path / "storage").glob("intelligence/**/_LATEST"))
