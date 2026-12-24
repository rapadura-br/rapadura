"""The web exporter writes `review_decisions`; this independent reader must accept it (P0-003, E03-REQ-16)."""

from __future__ import annotations

from pathlib import Path

import pytest

from rapadura_contracts.package import Package, read_latest
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import FileStorage

MESSAGE = "rapadura.review_decisions.v1.ReviewDecision"

pytestmark = [pytest.mark.integration, pytest.mark.contract, pytest.mark.p0]


def _read(sample_packages_dir: Path, name: str) -> Package:
    root = sample_packages_dir.parent / "web_review_decisions" / name
    return read_latest(FileStorage(root), "web", "review_decisions", required_messages=(MESSAGE,))


@pytest.mark.parametrize("name", ["empty", "two"])
def test_types_and_nullability_equal_the_descriptor(sample_packages_dir: Path, name: str) -> None:
    table = _read(sample_packages_dir, name).read_table(MESSAGE)

    assert table.schema.equals(arrow_schema(MESSAGE), check_metadata=False)


def test_rows_arrive_complete(sample_packages_dir: Path) -> None:
    package = _read(sample_packages_dir, "two")

    assert package.manifest["inputs"] == []
    assert package.read_table(MESSAGE).to_pylist() == [
        {
            "indicio_id": "a" * 64,
            "rule_version": 1,
            "decision": "REVIEW_DECISION_CONFIRMED",
            "decided_at": "2026-12-24T12:00:00.123Z",
        },
        {
            "indicio_id": "b" * 64,
            "rule_version": 2,
            "decision": "REVIEW_DECISION_DISCARDED",
            "decided_at": "2026-12-24T12:30:00.000Z",
        },
    ]
    assert _read(sample_packages_dir, "empty").read_table(MESSAGE).num_rows == 0
