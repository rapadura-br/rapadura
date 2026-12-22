"""A synthetic v1 collection, built entirely through the versioned contracts."""

from collections.abc import Callable
from datetime import datetime

import pyarrow as pa
import pytest
from rapadura_contracts.package import Package, PackageWriter, new_run_id, raw_key, utc_timestamp
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import storage_from_uri

EXPENSE = "rapadura.collections_ceap.v1.Expense"
SOURCE = "rapadura.collections_ceap.v1.SourceFile"


@pytest.fixture
def collection(
    storage_uri: str, fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]
) -> Callable[[str], Package]:
    def create(document: str) -> Package:
        writer = PackageWriter(
            storage_from_uri(storage_uri),
            "ingestion",
            "collections_ceap",
            "0.1.0",
            new_run_id(fixed_clock, hex_source),
            fixed_clock(),
        )
        key = raw_key("ceap", "f" * 64, "csv")
        source = {
            "year": 2026,
            "source_url": "https://fixture.invalid/source.zip",
            "raw_key": key,
            "sha256": "f" * 64,
            "size_bytes": 300,
            "row_count": 2,
            "fetched_at": utc_timestamp(fixed_clock()),
            "first_seen_run_id": writer.run_id,
            "content_sha256": "e" * 64,
        }
        writer.write_table(SOURCE, pa.Table.from_pylist([source], schema=arrow_schema(SOURCE)))
        schema = arrow_schema(EXPENSE)
        base = {f.name: "" if pa.types.is_string(f.type) else 0 for f in schema if not f.nullable}
        expenses = [
            {
                **base,
                "record_key": f"ceap:{letter * 64}:1",
                "raw_key": key,
                "year": 2026,
                "source_line": line,
                "deputy_registration_id": registration,
                "deputy_name": "Fixture Deputy",
                "supplier_name": "Fixture Supplier",
                "supplier_document": supplier,
                "subquota_description": "Raw fixture description",
            }
            for line, (letter, registration, supplier) in enumerate(
                [("a", "007", document), ("b", "", "00000000190")], start=1
            )
        ]
        writer.write_table(EXPENSE, pa.Table.from_pylist(expenses, schema=schema))
        return writer.commit(fixed_clock())

    return create
