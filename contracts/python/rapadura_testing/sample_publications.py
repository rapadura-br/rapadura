"""Generator of `contracts/testdata/publications/`, which the loader of the web service reads (E03 S3, P0-001, P0-003).

`uv run python -m rapadura_testing.sample_publications <dir>` rewrites every case. The samples are committed: Parquet
bytes may change with the pyarrow version, so regenerate only when a case changes. Every value is fictitious.
"""

from __future__ import annotations

import hashlib
import io
import shutil
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast

import pyarrow as pa
import pyarrow.parquet as pq

from rapadura_contracts.package import LATEST_FILE, MANIFEST_FILE, _manifest_bytes, dataset_prefix, file_name_for
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import FileStorage

POLITICIAN = "rapadura.publication.v1.Politician"
INDICIO = "rapadura.publication.v1.Indicio"
STARTED_AT = datetime(2026, 12, 26, 3, tzinfo=UTC)
# Fields of the contract before E03 S3.
CORE_POLITICIAN = ["politician_id"]
CORE_EVIDENCE = ["dataset", "raw_key", "record_key"]

type Row = dict[str, object]


def deputy(number: int, name: str | None = None, party: str | None = None, state: str | None = None) -> Row:
    return {"politician_id": f"camara:{number}", "deputy_name": name, "party": party, "state": state}


def citation(letter: str, **fields: object) -> Row:
    return {
        "dataset": "collections_ceap",
        "raw_key": f"rapadura-raw/ceap/{'f' * 64}.csv",
        "record_key": f"ceap:{letter * 64}:1",
        **fields,
    }


def indicio(letter: str, number: int, *evidence: Row, **fields: object) -> Row:
    return {
        "id": letter * 64,
        "politician_id": f"camara:{number}",
        "rule_id": "ceap_invalid_supplier_document",
        "rule_version": 1,
        "severity": "LOW",
        "evidence": list(evidence),
        "match_basis": "DIRECT_ID",
        "needs_rereview": False,
        **fields,
    }


LINK = "https://www.camara.leg.br/cota-parlamentar/documentos/publ/1/2026/"
COMPANY = citation(
    "a",
    issue_date="2026-02-03",
    document_value_cents=-123456789,
    document_url=f"{LINK}1.pdf",
    supplier_is_individual=False,
    supplier_name="Papelaria Exemplo",
)
PERSON = citation("b", issue_date="2026-02-04", document_value_cents=0, supplier_is_individual=True)
FIRST = (
    # Two deputies with one name, and a third without any finding.
    [
        deputy(101, "Ana Exemplo", "AAA", "SP"),
        deputy(102, "Ana Exemplo", None, "RJ"),
        deputy(103, "Bruno Exemplo", "BBB", "BA"),
    ],
    [indicio("a", 101, COMPANY), indicio("b", 102, PERSON)],
)
SECOND = (
    [deputy(101, "Ana Exemplo", "CCC", "SP"), deputy(104, "Carla Exemplo", "AAA", "MG")],
    [
        indicio("a", 101, COMPANY, rule_version=2, needs_rereview=True),
        indicio("d", 104, citation("d", document_value_cents=9007199254740993)),
    ],
)
# What a producer with a fault could send. "sentinel" marks everything that must never reach a page.
UNSAFE = (
    [deputy(101, "<script>alert(1)</script>", "AAA", "SP")],
    [
        indicio(
            "a",
            101,
            citation("a", supplier_is_individual=True, supplier_name="sentinel person"),
            citation("b", supplier_is_individual=False, supplier_name="sentinel trader 000.000.001-90"),
            citation("c", supplier_name="sentinel unknown", document_url="https://evil.test/sentinel"),
            citation("d", issue_date="2026-02-30", document_url="http://www.camara.leg.br/sentinel"),
            citation("e", issue_date="sentinel", document_url="https://www.camara.leg.br@evil.test/sentinel"),
            citation("f", document_url="javascript:alert('sentinel')//www.camara.leg.br/"),
            citation("f"),
            link={
                "suppliers": [
                    {"cnpj": "01234567000195", "name": "sentinel company", "is_one_person": True, "total_cents": 1}
                ],
                "people": [
                    {
                        "name": "sentinel owner",
                        "records": [{"dataset": "office_staff", "source_sha256": "e" * 64, "source_line": 2}],
                    }
                ],
            },
        ),
        indicio("b", 101, citation("1"), match_basis="SURNAME_ONLY"),
        indicio("c", 101),
        indicio("d", 101, citation("2"), citation("3", raw_key=" ")),
    ],
)

ONE = [deputy(101)]
FINDING = indicio("a", 101, citation("a"))
# Intact packages whose rows break the contract.
FLAWED = {
    "flawed-duplicate-deputy": ([deputy(101), deputy(101)], [FINDING]),
    "flawed-duplicate-indicio": (ONE, [FINDING, FINDING]),
    "flawed-unknown-deputy": (ONE, [indicio("a", 102, citation("a"))]),
    "flawed-indicio-id": (ONE, [FINDING | {"id": "A" * 64}]),
    "flawed-rule-version": (ONE, [FINDING | {"rule_version": 0}]),
}


def _citation(schema: pa.Schema) -> pa.Field:
    return cast("pa.ListType", schema.field("evidence").type).value_field


def _evidence(schema: pa.Schema, fields: list[pa.Field]) -> pa.Schema:
    index = schema.get_field_index("evidence")
    item = _citation(schema).with_type(pa.struct(fields))
    return schema.set(index, schema.field(index).with_type(pa.list_(item)))


def _schemas() -> dict[str, tuple[pa.Schema, pa.Schema]]:
    """Columns of the cases that differ from the current contract."""
    politician, indicio_ = arrow_schema(POLITICIAN), arrow_schema(INDICIO)
    fields = list(cast("pa.StructType", _citation(indicio_).type))
    later = pa.field("added_later", pa.string())
    version = indicio_.get_field_index("rule_version")
    return {
        "minimal": (
            pa.schema([politician.field(name) for name in CORE_POLITICIAN]),
            _evidence(indicio_, [field for field in fields if field.name in CORE_EVIDENCE]).remove(
                indicio_.get_field_index("link")
            ),
        ),
        "later-fields": (politician.append(later), _evidence(indicio_, [*fields, later])),
        "schema-missing-column": (politician, indicio_.remove(version)),
        "schema-wrong-type": (politician, indicio_.set(version, pa.field("rule_version", pa.int64(), nullable=False))),
        "schema-nullable-citation": (
            politician,
            _evidence(indicio_, [field.with_nullable(True) for field in fields]),
        ),
    }


def _table(rows: list[Row], schema: pa.Schema) -> pa.Table:
    return pa.Table.from_pylist(rows, schema=schema)


def _write(root: Path, suffix: str, tables: dict[str, pa.Table]) -> None:
    """Not `PackageWriter`: it refuses the schemas that the reader has to refuse too."""
    storage = FileStorage(root)
    prefix = dataset_prefix("intelligence", "publication")
    run_id = f"{STARTED_AT:%Y%m%dT%H%M%SZ}-{suffix}"
    files = []
    for message, table in tables.items():
        buffer = io.BytesIO()
        pq.write_table(table, buffer)
        data = buffer.getvalue()
        path = file_name_for(message)
        storage.write(f"{prefix}/{run_id}/{path}", data)
        files.append(
            {
                "path": path,
                "message": message,
                "rowCount": str(table.num_rows),
                "sizeBytes": str(len(data)),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )
    manifest: dict[str, object] = {
        "runId": run_id,
        "producer": "intelligence",
        "producerVersion": "0.0.0",
        "dataset": "publication",
        "schemaVersion": 1,
        "startedAt": f"{STARTED_AT:%Y-%m-%dT%H:%M:%SZ}",
        "finishedAt": f"{STARTED_AT + timedelta(minutes=5):%Y-%m-%dT%H:%M:%SZ}",
        "files": files,
    }
    storage.write(f"{prefix}/{run_id}/{MANIFEST_FILE}", _manifest_bytes(manifest))
    storage.write(f"{prefix}/{LATEST_FILE}", run_id.encode("ascii"))


def build(target: Path) -> None:
    """Write every case below `target`, replacing the earlier ones."""
    shutil.rmtree(target, ignore_errors=True)
    schemas = _schemas()
    cases: dict[str, tuple[list[Row], list[Row]]] = {
        "first": FIRST,
        "second": SECOND,
        "empty": ([], []),
        "unsafe": UNSAFE,
        **FLAWED,
        **dict.fromkeys(schemas, FIRST),
    }
    current = (arrow_schema(POLITICIAN), arrow_schema(INDICIO))
    for index, (case, (politicians, indicios)) in enumerate(cases.items(), start=1):
        politician_schema, indicio_schema = schemas.get(case, current)
        tables = {POLITICIAN: _table(politicians, politician_schema), INDICIO: _table(indicios, indicio_schema)}
        _write(target / case, f"{index:04x}", tables)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
