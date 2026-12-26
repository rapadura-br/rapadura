"""Synthetic v1 inputs, built entirely through the versioned contracts."""

import os
import re
import shutil
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

import pyarrow as pa
import pytest
from rapadura_contracts.package import Package, PackageWriter, new_run_id, raw_key, utc_timestamp
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import Storage, storage_from_uri

from rapadura_intelligence import build, job

EXPENSE = "rapadura.collections_ceap.v1.Expense"
DOCUMENT_URL = "https://www.camara.leg.br/cota-parlamentar/documentos/publ/1/2026/2.pdf"
SOURCE = "rapadura.collections_ceap.v1.SourceFile"


@pytest.fixture
def collection(fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]) -> Callable[[str], Package]:
    def create(document: str) -> Package:
        writer = PackageWriter(
            storage_from_uri(os.environ["RAPADURA_STORAGE_URI"]),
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
                "party": "ABC",
                "state": "SP",
                "issue_date": "2026-02-03",
                "document_value_cents": -12345,
                "document_url": DOCUMENT_URL,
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


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    project = tmp_path / "dbt"
    for folder in ("models", "macros", "tests"):
        shutil.copytree(build.PROJECT / folder, project / folder)
    for file in ("dbt_project.yml", "profiles.yml"):
        shutil.copyfile(build.PROJECT / file, project / file)
    monkeypatch.setattr(build, "PROJECT", project)
    return project


@pytest.fixture(params=["file", pytest.param("s3", marks=pytest.mark.s3)])
def store(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Storage:
    """Use the same isolated root in the test, the job and the recovery subprocess."""
    if request.param == "s3":
        request.getfixturevalue("s3_storage_uri")
        monkeypatch.setenv("AWS_ENDPOINT_URL_S3", os.environ["RAPADURA_TEST_S3_ENDPOINT"])
        monkeypatch.setenv("AWS_ACCESS_KEY_ID", os.environ.get("RAPADURA_TEST_S3_ACCESS_KEY", "rapadura-test"))
        monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", os.environ.get("RAPADURA_TEST_S3_SECRET_KEY", "rapadura-test-only"))
        monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    return storage_from_uri(os.environ["RAPADURA_STORAGE_URI"])


@pytest.fixture
def run_job(fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]) -> Callable[[], int]:
    return lambda: job.main(clock=fixed_clock, hex_source=hex_source)


@pytest.fixture
def reviews(fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]) -> Callable[..., Package]:
    def create(*decisions: dict[str, object]) -> Package:
        writer = PackageWriter(
            storage_from_uri(os.environ["RAPADURA_STORAGE_URI"]),
            "web",
            "review_decisions",
            "0.1.0",
            new_run_id(fixed_clock, hex_source),
            fixed_clock(),
        )
        message = "rapadura.review_decisions.v1.ReviewDecision"
        defaults = {
            "rule_version": 1,
            "decision": "REVIEW_DECISION_CONFIRMED",
            "decided_at": utc_timestamp(fixed_clock()),
        }
        rows = [defaults | row for row in decisions]
        writer.write_table(message, pa.Table.from_pylist(rows, schema=arrow_schema(message)))
        return writer.commit(fixed_clock())

    return create


@pytest.fixture
def rule_version(project: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[int], None]:
    """Simulate a new release in the isolated dbt project."""
    model = project / "models/rules/rule_ceap_invalid_supplier_document.sql"
    sql = model.read_text()

    def release(version: int) -> None:
        updated, count = re.subn(r"'version':\s*\d+", f"'version': {version}", sql)
        assert count == 1
        model.write_text(updated)
        monkeypatch.setattr(job, "__version__", f"1.0.{version}")

    return release


@pytest.fixture
def observer(store: Storage, monkeypatch: pytest.MonkeyPatch) -> Mock:
    observed = Mock(wraps=store)
    monkeypatch.setattr(job, "storage_from_uri", lambda uri: observed)
    return observed
