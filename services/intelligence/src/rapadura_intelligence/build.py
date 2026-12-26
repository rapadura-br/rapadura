"""Prepare the pinned inputs and rebuild the dbt project in a private scratch directory."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb
from rapadura_contracts.package import Package, PackageIntegrityError
from rapadura_contracts.schema import arrow_schema

EXPENSE = "rapadura.collections_ceap.v1.Expense"
SOURCE_FILE = "rapadura.collections_ceap.v1.SourceFile"
REVIEW_DECISION = "rapadura.review_decisions.v1.ReviewDecision"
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
    "document_url",
]
PROJECT = Path(__file__).resolve().parents[2] / "dbt"


def rebuild(collection: Package, database: Path, reviews: Package | None = None) -> None:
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
