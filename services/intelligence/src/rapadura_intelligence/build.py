"""Prepare the pinned inputs and rebuild the dbt project in a private scratch directory."""

import os
import shutil
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

import duckdb
import pyarrow as pa  # type: ignore[import-untyped]
from rapadura_contracts.package import Package, PackageIntegrityError
from rapadura_contracts.schema import arrow_schema

EXPENSE = "rapadura.collections_ceap.v1.Expense"
SOURCE_FILE = "rapadura.collections_ceap.v1.SourceFile"
REVIEW_DECISION = "rapadura.review_decisions.v1.ReviewDecision"
# Datasets the rules that connect people need (INIT-04). Table of the dbt project and columns by message.
LINK_INPUTS: dict[str, dict[str, tuple[str, list[str]]]] = {
    "company_partners": {
        "rapadura.company_partners.v1.Partner": (
            "partners",
            [
                "company_root",
                "name_key",
                "person_key",
                "qualification_code",
                "start_date",
                "source_file",
                "source_line",
            ],
        ),
        "rapadura.company_partners.v1.SupplierName": (
            "supplier_names",
            ["expense_record_key", "name_key", "person_key"],
        ),
        "rapadura.company_partners.v1.SourceFile": ("partner_files", ["file_name", "sha256", "key_id"]),
    },
    "office_staff": {
        "rapadura.office_staff.v1.StaffMember": (
            "staff_members",
            [
                "deputy_registration_id",
                "staff_name",
                "name_key",
                "appointed_on",
                "first_seen_on",
                "last_seen_on",
                "source_sha256",
                "source_line",
            ],
        ),
        "rapadura.office_staff.v1.SourceFile": ("staff_files", ["file_date", "sha256", "key_id"]),
    },
}
# The dbt project sees nothing else of an expense.
EXPENSE_COLUMNS = [
    "record_key",
    "raw_key",
    "deputy_registration_id",
    "deputy_name",
    "party",
    "state",
    "supplier_document",
    "supplier_name",
    "issue_date",
    "document_value_cents",
    "disallowed_value_cents",
    "subquota_number",
    "document_id",
    "document_url",
]
PROJECT = Path(__file__).resolve().parents[2] / "dbt"


def _link_tables(links: Mapping[str, Package]) -> dict[str, pa.Table]:
    """The tables of every link dataset, empty for a package that does not exist yet."""
    tables: dict[str, pa.Table] = {}
    keys: set[object] = set()
    for dataset, messages in LINK_INPUTS.items():
        for message, (name, columns) in messages.items():
            package = links.get(dataset)
            table = arrow_schema(message).empty_table() if package is None else package.read_table(message)
            tables[name] = table.select(columns)
            if "key_id" in columns:
                keys |= set(table.column("key_id").to_pylist())
    if len(keys) > 1:
        # Made with different secrets, no key of one package would ever match the other.
        raise PackageIntegrityError("the packages that name people have different keys")
    return tables


def rebuild(
    collection: Package, database: Path, reviews: Package | None = None, links: Mapping[str, Package] | None = None
) -> None:
    expenses = collection.read_table(EXPENSE).select(EXPENSE_COLUMNS)
    sources = collection.read_table(SOURCE_FILE).select(["raw_key"])
    schema = arrow_schema(REVIEW_DECISION)
    decisions = schema.empty_table() if reviews is None else reviews.read_table(REVIEW_DECISION).select(schema.names)
    if not decisions.schema.equals(schema):
        raise PackageIntegrityError("invalid required review columns")
    with duckdb.connect(database) as db:
        db.register("pinned", expenses)
        db.execute("create table expenses as select * from pinned")
        db.register("pinned_sources", sources)
        db.execute("create table source_files as select * from pinned_sources")
        db.register("pinned_reviews", decisions)
        db.execute("create table decisions as select * from pinned_reviews")
        for name, table in _link_tables(links or {}).items():
            db.from_arrow(table).create(name)

    work = database.parent
    shutil.copyfile(PROJECT / "profiles.yml", work / "profiles.yml")
    # Keep dbt output, including any failing rows, out of the job event stream.
    subprocess.run(  # noqa: S603 - fixed executable and arguments from the installed project
        [
            Path(sys.executable).with_name("dbt"),
            "build",
            "--project-dir",
            PROJECT,
            "--profiles-dir",
            work,
            "--target-path",
            work / "target",
            "--log-path",
            work / "logs",
            "--no-send-anonymous-usage-stats",
        ],
        cwd=work,
        env={**os.environ, "RAPADURA_DBT_DUCKDB_PATH": str(database), "DBT_LOG_LEVEL_FILE": "none"},
        capture_output=True,
        check=True,
    )
