"""Rule 1: the owner of a supplier works in the office of the deputy (INIT-04 S4, LS-REQ-08 to 13, 16 and 23)."""

import json
import os
from collections.abc import Callable
from datetime import datetime

import pyarrow as pa
import pytest
from rapadura_contracts.package import Package, PackageWriter, new_run_id, read_latest
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import Storage, storage_from_uri

from .test_publication import inspect_publication
from .test_replay import Collection, Job, replace_table, snapshot

pytestmark = [pytest.mark.integration, pytest.mark.p0]

EXPENSE = "rapadura.collections_ceap.v1.Expense"
PARTNERS = "rapadura.company_partners.v1"
STAFF = "rapadura.office_staff.v1"
RULE = "ceap_office_staff_supplier"
# Synthetic, with valid check digits, so the rule about documents stays silent.
CNPJ, BRANCH, OTHER_CNPJ, CPF = "01234567000195", "01234567000276", "11222333000181", "00000000191"
PARTNERS_FILE, STAFF_FILE = "a" * 64, "b" * 64

Row = dict[str, object]
Publish = Callable[..., list[tuple]]


def expense(letter: str = "a", **changes: object) -> Row:
    return {
        "record_key": f"ceap:{letter * 64}:1",
        "document_id": f"doc-{letter}",
        "deputy_registration_id": "007",
        "supplier_document": CNPJ,
        "supplier_name": "Videos Sinteticos LTDA",
        "issue_date": "2026-03-10",
        "document_value_cents": 100_000,
        "disallowed_value_cents": None,
        "subquota_number": 5,
    } | changes


def partner(**changes: object) -> Row:
    return {
        "company_root": CNPJ[:8],
        "partner_name": "ANA SINTETICA",
        "name_key": "ana",
        "person_key": "ana-1",
        "qualification_code": "49",
        "start_date": "2020-01-01",
        "source_file": "Socios0.zip",
        "source_line": 11,
    } | changes


def staff(**changes: object) -> Row:
    return {
        "deputy_registration_id": "007",
        "staff_name": "Ana Sintética",
        "name_key": "ana",
        "appointed_on": "2026-02-01",
        "history_start_on": "2019-02-01",
        "first_seen_on": "2026-02-03",
        "last_seen_on": "2026-12-01",
        "source_sha256": STAFF_FILE,
        "source_line": 22,
    } | changes


@pytest.fixture
def store() -> Storage:
    """One storage: every test here builds the project, and the job runs on both elsewhere."""
    return storage_from_uri(os.environ["RAPADURA_STORAGE_URI"])


@pytest.fixture
def package(fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]) -> Callable[..., Package]:
    """Write an ingestion package with these rows. Columns left out get an empty value."""

    def create(dataset: str, tables: dict[str, list[Row]]) -> Package:
        writer = PackageWriter(
            storage_from_uri(os.environ["RAPADURA_STORAGE_URI"]),
            "ingestion",
            dataset,
            "0.1.0",
            new_run_id(fixed_clock, hex_source),
            fixed_clock(),
        )
        for message, rows in tables.items():
            schema = arrow_schema(message)
            empty = {f.name: "" if pa.types.is_string(f.type) else 0 for f in schema if not f.nullable}
            writer.write_table(message, pa.Table.from_pylist([empty | row for row in rows], schema=schema))
        return writer.commit(fixed_clock())

    return create


@pytest.fixture
def publish(store: Storage, collection: Collection, package: Callable[..., Package], run_job: Job) -> Publish:
    """Run the job over these rows and return the findings of the rule."""

    def create(
        *expenses: Row,
        partners: list[Row] | None = None,
        members: list[Row] | None = None,
        names: list[Row] | None = None,
    ) -> list[tuple]:
        source = collection(CPF)
        table = source.read_table(EXPENSE)
        base = table.to_pylist()[0]
        rows = [base | {"source_line": line} | row for line, row in enumerate(expenses or (expense(),), start=1)]
        replace_table(source, "expenses.parquet", pa.Table.from_pylist(rows, schema=table.schema))
        package(
            "company_partners",
            {
                f"{PARTNERS}.Partner": [partner()] if partners is None else partners,
                f"{PARTNERS}.SupplierName": names or [],
                f"{PARTNERS}.SourceFile": [{"file_name": "Socios0.zip", "sha256": PARTNERS_FILE, "key_id": "k"}],
            },
        )
        package(
            "office_staff",
            {
                f"{STAFF}.StaffMember": [staff()] if members is None else members,
                f"{STAFF}.SourceFile": [{"file_date": "2026-12-01", "sha256": STAFF_FILE, "key_id": "k"}],
            },
        )
        assert run_job() == 0
        return [row for row in inspect_publication(store)[2] if row[2] == RULE]

    return create


def test_an_owner_who_works_in_the_office_becomes_a_finding(publish: Publish) -> None:
    [finding] = publish(expense())
    assert finding[1:5] == ("camara:007", RULE, 1, "LOW")
    assert (finding[6], finding[7]) == ("DIRECT_ID", False)
    [citation] = finding[5]
    assert (citation["record_key"], citation["supplier_name"]) == (f"ceap:{'a' * 64}:1", "Videos Sinteticos LTDA")
    assert finding[8] == {
        "suppliers": [{"cnpj": CNPJ, "name": "Videos Sinteticos LTDA", "is_one_person": False, "total_cents": 100_000}],
        "people": [
            {
                "name": "Ana Sintética",
                "records": [
                    {
                        "dataset": "company_partners",
                        "source_sha256": PARTNERS_FILE,
                        "source_line": 11,
                        "starts_on": "2020-01-01",
                        "ends_on": None,
                    },
                    {
                        "dataset": "office_staff",
                        "source_sha256": STAFF_FILE,
                        "source_line": 22,
                        "starts_on": "2026-02-01",
                        "ends_on": None,
                    },
                ],
            }
        ],
    }


@pytest.mark.parametrize(
    "rows",
    [
        {"partners": [partner(qualification_code="10")]},
        {"partners": [partner(qualification_code="05")]},
        {"partners": [partner(name_key="bia")]},
        {"partners": [partner(company_root="99999999")]},
        {"partners": [partner(start_date="2026-03-11")]},
        {"members": [staff(deputy_registration_id="008")]},
        {"members": [staff(appointed_on="2026-03-11", first_seen_on="2026-03-12")]},
        {"members": [staff(appointed_on=None, first_seen_on="2026-03-12")]},
        {"members": [staff(appointed_on="2025-01-01", first_seen_on="2025-01-02", last_seen_on="2025-09-09")]},
        {"members": [staff(staff_name="Ana")]},
    ],
    ids=[
        "director",
        "administrator",
        "another-name",
        "another-company",
        "joined-the-company-later",
        "another-office",
        "appointed-later",
        "seen-later",
        "left-over-six-months-before",
        "single-name",
    ],
)
def test_a_coincidence_is_not_a_finding(publish: Publish, rows: dict[str, list[Row]]) -> None:
    assert publish(expense(), **rows) == []


@pytest.mark.parametrize(
    "changes",
    [
        {"subquota_number": 10},
        {"document_value_cents": 0},
        {"document_value_cents": -100},
        {"issue_date": None},
        {"issue_date": "10/03/2026"},
        {"deputy_registration_id": ""},
        {"supplier_document": "00000000000006"},
        {"supplier_document": ""},
    ],
    ids=["phone", "no-value", "credit", "no-date", "bad-date", "leadership", "source-code", "no-document"],
)
def test_other_expenses_do_not_count(publish: Publish, changes: Row) -> None:
    roots = [partner(), partner(company_root="00000000")]
    assert publish(expense(**changes), partners=roots) == []


def test_six_months_after_leaving_still_count(publish: Publish) -> None:
    left = staff(appointed_on="2025-01-01", first_seen_on="2025-01-02", last_seen_on="2025-09-10")
    [finding] = publish(expense(), members=[left])
    records = finding[8]["people"][0]["records"]
    assert [(record["starts_on"], record["ends_on"]) for record in records] == [
        ("2020-01-01", None),
        ("2025-01-01", "2025-09-10"),
    ]


def test_branches_and_all_the_people_make_one_finding(publish: Publish) -> None:
    [finding] = publish(
        expense("a"),
        expense("b", supplier_document=BRANCH, issue_date="2026-04-10"),
        partners=[partner(), partner(name_key="bia", person_key="bia-1", source_line=12)],
        members=[staff(), staff(name_key="bia", staff_name="Bia Sintética", source_line=23)],
    )
    assert len(finding[5]) == 2
    assert [person["name"] for person in finding[8]["people"]] == ["Ana Sintética", "Bia Sintética"]
    assert finding[8]["suppliers"][0]["total_cents"] == 200_000


def test_two_suppliers_make_two_findings(publish: Publish) -> None:
    findings = publish(
        expense("a"),
        expense("b", supplier_document=OTHER_CNPJ),
        partners=[partner(), partner(company_root=OTHER_CNPJ[:8], source_line=12)],
    )
    assert len({finding[0] for finding in findings}) == 2


def test_the_total_counts_a_document_once_without_what_was_disallowed(publish: Publish) -> None:
    paid = {"document_id": "same", "document_value_cents": 90_000, "disallowed_value_cents": 40_000}
    [finding] = publish(expense("a", **paid), expense("b", **paid), expense("c"))
    assert finding[8]["suppliers"][0]["total_cents"] == 150_000


@pytest.mark.parametrize(
    ("document", "name", "cnpj"),
    [
        (OTHER_CNPJ, "ANA SINTETICA", OTHER_CNPJ),
        (OTHER_CNPJ, "Ana Sintetica 000.000.001-91", OTHER_CNPJ),
        (CPF, "ANA SINTETICA", None),
    ],
    ids=["sole-proprietor", "cpf-in-the-name", "person"],
)
def test_a_supplier_that_is_one_person_is_not_named_in_the_evidence(
    publish: Publish, document: str, name: str, cnpj: str | None
) -> None:
    [finding] = publish(
        expense(supplier_document=document, supplier_name=name),
        partners=[],
        names=[{"expense_record_key": f"ceap:{'a' * 64}:1", "name_key": "ana"}],
    )
    [supplier] = finding[8]["suppliers"]
    assert (supplier["cnpj"], supplier["is_one_person"]) == (cnpj, True)
    assert supplier["name"] == (name if "000" not in name else None)
    assert finding[5][0]["supplier_name"] is None
    assert [record["dataset"] for record in finding[8]["people"][0]["records"]] == ["office_staff"]
    assert not any(cpf in str(finding) for cpf in (CPF, "000.000.001"))


@pytest.mark.parametrize("name", ["ANA SINTETICA LTDA", "Vídeos Ana  Sintética - ME"])
def test_a_company_named_after_the_person_is_not_named_in_the_evidence(publish: Publish, name: str) -> None:
    # The name hides on every expense of the supplier, even when only one of them has it.
    [finding] = publish(expense("a", supplier_name=name), expense("b"))
    assert [citation["supplier_name"] for citation in finding[5]] == [None, None]
    assert finding[8]["suppliers"][0]["is_one_person"] is True


def test_an_owner_found_in_two_places_cites_each_expense_once(publish: Publish) -> None:
    [finding] = publish(expense(), names=[{"expense_record_key": f"ceap:{'a' * 64}:1", "name_key": "ana"}])
    assert [citation["supplier_name"] for citation in finding[5]] == [None]
    assert finding[8]["suppliers"][0]["total_cents"] == 100_000


def test_a_later_expense_keeps_the_id(publish: Publish) -> None:
    [first] = publish(expense("b"))
    # The key of the new expense sorts first; the date is what counts.
    [grown] = publish(expense("b"), expense("a", issue_date="2026-05-10"))
    assert (grown[0], len(grown[5])) == (first[0], 2)
    assert [citation["issue_date"] for citation in grown[5]] == ["2026-03-10", "2026-05-10"]


def test_people_are_named_only_in_the_link(
    publish: Publish, store: Storage, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    [finding] = publish(expense(supplier_name="Videos LTDA"))
    logs = capsys.readouterr()
    manifest = read_latest(store, "intelligence", "publication").manifest
    public = json.dumps([finding[:8], manifest, logs.out, logs.err], ensure_ascii=False).upper()
    assert "SINT" not in public
    assert [entry["dataset"] for entry in manifest["inputs"]] == [
        "collections_ceap",
        "company_partners",
        "office_staff",
    ]  # type: ignore[attr-defined]


def test_new_staff_publishes_again_over_the_same_collection(
    publish: Publish, store: Storage, package: Callable[..., Package], run_job: Job
) -> None:
    [finding] = publish(expense())
    package(
        "office_staff",
        {
            f"{STAFF}.StaffMember": [staff(name_key="bia", staff_name="Bia Sintética")],
            f"{STAFF}.SourceFile": [{"file_date": "2026-12-02", "sha256": STAFF_FILE, "key_id": "k"}],
        },
    )
    assert run_job() == 0
    assert finding[0] not in {row[0] for row in inspect_publication(store)[2]}


def test_keys_of_different_secrets_stop_the_run(
    publish: Publish, store: Storage, package: Callable[..., Package], run_job: Job
) -> None:
    publish(expense())
    before = snapshot(store)
    package(
        "office_staff",
        {
            f"{STAFF}.StaffMember": [staff()],
            f"{STAFF}.SourceFile": [{"file_date": "2026-12-02", "sha256": STAFF_FILE, "key_id": "another"}],
        },
    )
    assert run_job() == 1
    assert snapshot(store) == before


def test_a_link_to_an_unknown_file_stops_the_run(publish: Publish) -> None:
    with pytest.raises(AssertionError):
        publish(expense(), partners=[partner(source_file="Socios7.zip")])
