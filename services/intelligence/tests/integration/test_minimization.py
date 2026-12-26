"""What the publication says about people (INV-6, AD-32, E03-REQ-25 and E03-REQ-26)."""

from collections.abc import Callable
from pathlib import Path

import pyarrow as pa
import pytest
from rapadura_contracts.package import Package
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import FileStorage

from rapadura_intelligence import build

from .conftest import DOCUMENT_URL
from .test_publication import inspect_publication
from .test_replay import replace_table

pytestmark = [pytest.mark.integration, pytest.mark.p0]

# Synthetic documents with wrong check digits, so every expense becomes a finding.
CPF = "000.000.001-90"
CNPJ = "012.345.670/0019-6"
# Text columns the publication never copies.
PRIVATE = [
    "parliamentary_card_number",
    "subquota_description",
    "subquota_specification_description",
    "document_number",
    "route",
    "batch_number",
    "refund_request_number",
    "deputy_id",
    "document_id",
]


@pytest.fixture
def publish(
    collection: Callable[[str], Package], run_job: Callable[[], int], tmp_path: Path
) -> Callable[..., tuple[dict[str, tuple], dict[str, dict]]]:
    """Publish the given expenses. Return the deputies by id and the citations by record key."""

    def create(*expenses: dict[str, object]) -> tuple[dict[str, tuple], dict[str, dict]]:
        package = collection(CPF)
        base = package.read_table(build.EXPENSE).to_pylist()[0] | {field: f"private {field}" for field in PRIVATE}
        rows = [
            base | {"record_key": f"ceap:{'abcdef'[index] * 64}:1", "source_line": index} | expense
            for index, expense in enumerate(expenses, start=1)
        ]
        replace_table(package, "expenses.parquet", pa.Table.from_pylist(rows, schema=arrow_schema(build.EXPENSE)))
        assert run_job() == 0
        _, politicians, findings = inspect_publication(FileStorage(tmp_path / "storage"))
        text = repr((politicians, findings))
        for private in ("private", "000.000.001", "00000000190", "345.670", "01234567"):
            assert private not in text
        citations = {}
        for finding in findings:
            [citation] = finding[5]
            citations[citation["record_key"]] = citation | {"politician_id": finding[1]}
        assert len(citations) == len(expenses)
        return {row[0]: row[1:] for row in politicians}, citations

    return create


def test_a_person_is_never_named_and_a_company_is(publish: Callable) -> None:
    _, citations = publish(
        {"supplier_document": CPF, "supplier_name": "private person"},
        {"supplier_document": CNPJ, "supplier_name": "Papelaria"},
        # The name of a sole trader often ends with the CPF of the owner.
        {"supplier_document": CNPJ, "supplier_name": "private trader 00000000190"},
        {"supplier_document": CNPJ, "supplier_name": "private trader 000.000.001-90"},
    )
    assert [(row["supplier_is_individual"], row["supplier_name"]) for row in citations.values()] == [
        (True, None),
        (False, "Papelaria"),
        (False, None),
        (False, None),
    ]


def test_each_citation_keeps_the_values_of_its_own_expense(publish: Callable) -> None:
    # Two deputies with the same name and the same supplier: only the registration tells them apart.
    politicians, citations = publish(
        {"deputy_registration_id": "007", "document_value_cents": -9007199254740993, "issue_date": "2024-02-29"},
        {"deputy_registration_id": "008", "document_value_cents": 0, "issue_date": None, "state": "RJ"},
        {"deputy_registration_id": "007", "document_value_cents": 1, "document_url": "https://evil.test/private"},
    )
    assert politicians == {
        "camara:007": ("Fixture Deputy", "ABC", "SP"),
        "camara:008": ("Fixture Deputy", "ABC", "RJ"),
    }
    assert [
        (row["politician_id"], row["document_value_cents"], row["issue_date"], row["document_url"])
        for row in citations.values()
    ] == [
        ("camara:007", -9007199254740993, "2024-02-29", DOCUMENT_URL),
        ("camara:008", 0, None, DOCUMENT_URL),
        ("camara:007", 1, "2026-02-03", None),
    ]


def test_a_field_with_two_values_is_left_out(publish: Callable) -> None:
    politicians, _ = publish({"party": "ABC", "state": "SP"}, {"party": "XYZ", "state": ""})
    assert politicians == {"camara:007": ("Fixture Deputy", None, "SP")}
