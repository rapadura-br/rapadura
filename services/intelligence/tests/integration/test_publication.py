"""Consumer-side checks on the actual files, independent of the producer and collection factory."""

import hashlib
import io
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
from rapadura_contracts.storage import FileStorage, Storage

from rapadura_intelligence import job

from .conftest import DOCUMENT_URL

pytestmark = [pytest.mark.integration, pytest.mark.p0]

POLITICIAN = "rapadura.publication.v1.Politician"
INDICIO = "rapadura.publication.v1.Indicio"


def inspect_publication(storage: Storage, reviews: Package | None = None) -> tuple[str, list[tuple], list[tuple]]:
    """Discover the run, its pinned source and every cited row from the storage root alone."""
    prefix = "intelligence/publication/v1"
    run_id = storage.read(f"{prefix}/_LATEST").decode()
    run = f"{prefix}/{run_id}"
    manifest = json.loads(storage.read(f"{run}/_manifest.json"))
    assert manifest["runId"] == run_id
    assert manifest["producer"] == "intelligence"
    assert manifest["dataset"] == "publication"
    assert manifest["schemaVersion"] == 1
    source, *extra = manifest["inputs"]
    # Packages that connect people come between the collection and the reviews.
    extra = [entry for entry in extra if entry["producer"] != "ingestion"]
    if reviews is None:
        assert not extra
    else:
        data = storage.read(f"web/review_decisions/v1/{reviews.run_id}/_manifest.json")
        assert extra == [
            {
                "producer": "web",
                "dataset": "review_decisions",
                "runId": reviews.run_id,
                "manifestSha256": hashlib.sha256(data).hexdigest(),
            }
        ]
    assert (source["producer"], source["dataset"]) == ("ingestion", "collections_ceap")
    collection = f"ingestion/collections_ceap/v1/{source['runId']}"
    original = storage.read(f"{collection}/_manifest.json")
    assert source["manifestSha256"] == hashlib.sha256(original).hexdigest()

    assert {file["path"]: file["message"] for file in manifest["files"]} == {
        "politicians.parquet": POLITICIAN,
        "indicios.parquet": INDICIO,
    }
    with duckdb.connect() as db:
        for file in manifest["files"]:
            data = storage.read(f"{run}/{file['path']}")
            assert hashlib.sha256(data).hexdigest() == file["sha256"]
            table = pq.read_table(io.BytesIO(data))
            assert table.schema.equals(arrow_schema(file["message"]))
            db.register(Path(file["path"]).stem, table)
        for file in json.loads(original)["files"]:
            data = storage.read(f"{collection}/{file['path']}")
            db.register(Path(file["path"]).stem, pq.read_table(io.BytesIO(data)))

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
    return run_id, politicians, findings


def test_publication_schema() -> None:
    def required(name: str, dtype: pa.DataType | None = None) -> pa.Field:
        return pa.field(name, dtype or pa.string(), nullable=False)

    evidence = pa.struct(
        [
            required("dataset"),
            required("raw_key"),
            required("record_key"),
            pa.field("issue_date", pa.string()),
            pa.field("document_value_cents", pa.int64()),
            pa.field("document_url", pa.string()),
            pa.field("supplier_is_individual", pa.bool_()),
            pa.field("supplier_name", pa.string()),
        ]
    )
    record = pa.struct(
        [
            required("dataset"),
            required("source_sha256"),
            required("source_line", pa.int64()),
            pa.field("starts_on", pa.string()),
            pa.field("ends_on", pa.string()),
        ]
    )
    supplier = pa.struct(
        [
            pa.field("cnpj", pa.string()),
            pa.field("name", pa.string()),
            required("is_one_person", pa.bool_()),
            required("total_cents", pa.int64()),
        ]
    )
    person = pa.struct([required("name"), required("records", pa.list_(required("item", record)))])
    link = pa.struct(
        [
            required("suppliers", pa.list_(required("item", supplier))),
            required("people", pa.list_(required("item", person))),
        ]
    )
    assert arrow_schema(POLITICIAN) == pa.schema(
        [
            required("politician_id"),
            pa.field("deputy_name", pa.string()),
            pa.field("party", pa.string()),
            pa.field("state", pa.string()),
        ]
    )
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
            pa.field("link", link),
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
    prefix = "intelligence/publication/v1"
    assert [key for key in reads if not key.startswith(f"{package.prefix}/")] == [
        "web/review_decisions/v1/_LATEST",
        "ingestion/company_partners/v1/_LATEST",
        "ingestion/office_staff/v1/_LATEST",
        f"{prefix}/_LATEST",
    ]
    run_id, politicians, findings = inspect_publication(FileStorage(root))
    assert writes == [
        f"{prefix}/{run_id}/politicians.parquet",
        f"{prefix}/{run_id}/indicios.parquet",
        f"{prefix}/{run_id}/_manifest.json",
        f"{prefix}/_LATEST",
    ]
    # With or without a finding (AD-32).
    assert politicians == [("camara:007", "Fixture Deputy", "ABC", "SP")]
    assert (
        findings
        == [
            (
                "df4d13381b82b69ad328f7d50b324cc4f35cbc6f23ef22cd4b5060118d175bb5",
                "camara:007",
                "ceap_invalid_supplier_document",
                2,
                "LOW",
                [
                    {
                        "dataset": "collections_ceap",
                        "record_key": f"ceap:{'a' * 64}:1",
                        "raw_key": f"rapadura-raw/ceap/{'f' * 64}.csv",
                        "issue_date": "2026-02-03",
                        "document_value_cents": -12345,
                        "document_url": DOCUMENT_URL,
                        "supplier_is_individual": True,
                        "supplier_name": None,
                    }
                ],
                "DIRECT_ID",
                False,
                None,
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
    project: Path,
    tmp_path: Path,
    collection: Callable[[str], Package],
    fixed_clock: Callable[[], datetime],
    hex_source: Callable[[int], str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    collection("00000000190")
    assert job.main(clock=fixed_clock, hex_source=hex_source) == 0
    original_run, _, original_findings = inspect_publication(FileStorage(tmp_path / "storage"))
    # Rebuild the same pinned input into a fresh destination, independent of replay policy.
    rebuilt = tmp_path / "rebuilt"
    shutil.copytree(tmp_path / "storage/ingestion", rebuilt / "ingestion")
    monkeypatch.setenv("RAPADURA_STORAGE_URI", rebuilt.as_uri())

    # Inject at the rule boundary in a private project without changing the eligibility filters.
    (project / "models/injected.sql").write_text("""
        with direct as (select * from {{ ref('rule_ceap_invalid_supplier_document') }})
        select * from direct
        union all
        select * replace ('SURNAME_ONLY' as match_basis) from direct where politician_id is not null
        union all
        select * replace ([] as evidence) from direct where politician_id is not null
    """)
    macros = project / "macros/rules.sql"
    sql = macros.read_text()
    assert "ref('rule_' ~ rule_id)" in sql
    macros.write_text(
        sql.replace(
            "'rule_' ~ rule_id", "'injected' if rule_id == 'ceap_invalid_supplier_document' else 'rule_' ~ rule_id"
        )
    )
    assert job.main(clock=fixed_clock, hex_source=hex_source) == 0
    rebuilt_run, politicians, findings = inspect_publication(FileStorage(rebuilt))
    assert rebuilt_run != original_run
    assert findings == original_findings
    assert politicians == [("camara:007", "Fixture Deputy", "ABC", "SP")]
    [finding] = findings
    assert finding[6] == "DIRECT_ID"
    assert len(finding[5]) == 1


@pytest.mark.p1
def test_a_failing_build_publishes_nothing_and_logs_no_row(
    project: Path,
    tmp_path: Path,
    collection: Callable[[str], Package],
    fixed_clock: Callable[[], datetime],
    hex_source: Callable[[int], str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    document = "00000000190"
    collection(document)
    # A data test that fails and returns the supplier document as its failing row.
    (project / "tests/leaks_document.sql").write_text("select supplier_document from {{ ref('int_ceap_expenses') }}")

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
