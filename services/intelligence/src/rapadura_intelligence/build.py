"""Prepare the pinned inputs and rebuild the dbt project in a private scratch directory."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb
from rapadura_contracts.package import Package

EXPENSE = "rapadura.collections_ceap.v1.Expense"
SOURCE_FILE = "rapadura.collections_ceap.v1.SourceFile"
PROJECT = Path(__file__).resolve().parents[2] / "dbt"


def rebuild(collection: Package, database: Path) -> None:
    expenses = collection.read_table(EXPENSE).select(
        ["record_key", "raw_key", "deputy_registration_id", "supplier_document"]
    )
    sources = collection.read_table(SOURCE_FILE).select(["raw_key"])
    with duckdb.connect(database) as db:
        db.register("pinned", expenses)
        db.execute("create table expenses as select * from pinned")
        db.register("pinned_sources", sources)
        db.execute("create table source_files as select * from pinned_sources")
        # Before the first review there is no web run to record in the manifest.
        db.execute("create table decisions (indicio_id varchar, rule_version integer)")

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
