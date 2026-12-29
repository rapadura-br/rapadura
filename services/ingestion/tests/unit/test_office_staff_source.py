"""The employees file of the Câmara and the history made from it, with made-up people (LS-REQ-16, 19, 20)."""

import pytest

from rapadura_ingestion.person_keys import PersonKeys
from rapadura_ingestion.sources.ceap import SchemaMismatch
from rapadura_ingestion.sources.office_staff import ParsedStaff, merge_history, parse_staff
from tests.office_staff import OFFICE, staff_file, staff_line

pytestmark = [pytest.mark.unit, pytest.mark.p0]

KEYS = PersonKeys("test-only-" * 4)


def test_only_people_in_the_office_of_a_deputy_are_kept() -> None:
    content = staff_file(
        staff_line("Deputada Sintética", group="5"),
        staff_line("Servidor Sintético", office=""),
        staff_line("Lider Sintético", office="https://dadosabertos.camara.leg.br/api/v2/partidos/1"),
        staff_line("José Sintético", appointed="", since="2020-01-31"),
    )
    parsed = parse_staff(content, KEYS)
    assert parsed.row_count == 4
    assert parsed.rows == [
        {
            "deputy_registration_id": "7",
            "staff_name": "José Sintético",
            "name_key": KEYS.name_key("JOSE SINTETICO"),
            "appointed_on": None,
            "history_start_on": "2020-01-31",
            "source_line": 5,
        }
    ]


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"\xff\xfe",
        b"<html>PESSOA SECRETA</html>",
        staff_file(),
        staff_file(staff_line("PESSOA SECRETA", office="")),
        staff_file(staff_line("PESSOA SECRETA", group="")),
        staff_file(staff_line("123")),
        staff_file(staff_line("PESSOA SECRETA", office=f"{OFFICE}/PESSOA SECRETA")),
        staff_file(staff_line("PESSOA SECRETA", appointed="31/01/2020")),
        staff_file(staff_line("PESSOA SECRETA", since="2020-02-30")),
        staff_file(staff_line("PESSOA SECRETA"), '"1";"6";"PESSOA SECRETA"'),
        staff_file(staff_line("PESSOA SECRETA"), '"1";"PESSOA "SECRETA"'),
        staff_file(staff_line("PESSOA SECRETA")).replace(b"uriLotacao", b"nome"),
    ],
    ids=[
        "empty",
        "encoding",
        "html",
        "no-rows",
        "no-office",
        "group",
        "name",
        "office",
        "appointed",
        "since",
        "columns",
        "csv",
        "header",
    ],
)
def test_a_changed_format_stops_without_naming_anyone(content: bytes) -> None:
    with pytest.raises(SchemaMismatch) as refused:
        parse_staff(content, KEYS)
    assert "SECRETA" not in str(refused.value)
    assert refused.value.__suppress_context__ or refused.value.__context__ is None


def _merge(previous: list[dict[str, object]], day: int, *lines: str) -> list[dict[str, object]]:
    parsed: ParsedStaff = parse_staff(staff_file(*lines), KEYS)
    return merge_history(previous, parsed, file_date=f"2026-12-{day:02}", sha256=f"{day:064}", keys=KEYS)


def _seen(rows: list[dict[str, object]]) -> list[tuple[object, ...]]:
    return [
        tuple(row[name] for name in ("staff_name", "appointed_on", "first_seen_on", "last_seen_on", "source_line"))
        for row in rows
    ]


def test_who_leaves_keeps_the_last_date_and_a_new_appointment_is_another_row() -> None:
    first = _merge([], 1, staff_line("Ana Sintética"), staff_line("Bia Sintética"))
    later = _merge(first, 5, staff_line("Bia Sintética"), staff_line("Ana Sintética", appointed="2026-12-04"))
    assert _seen(later) == [
        ("Ana Sintética", "2026-02-05", "2026-12-01", "2026-12-01", 2),
        ("Ana Sintética", "2026-12-04", "2026-12-05", "2026-12-05", 3),
        ("Bia Sintética", "2026-02-05", "2026-12-01", "2026-12-05", 2),
    ]
    assert [row["source_sha256"] for row in later] == [f"{1:064}", f"{5:064}", f"{5:064}"]


def test_the_same_person_in_two_offices_has_two_rows() -> None:
    other = "https://dadosabertos.camara.leg.br/api/v2/deputados/8"
    rows = _merge([], 1, staff_line("Ana Sintética"), staff_line("Ana Sintética", office=other))
    assert [row["deputy_registration_id"] for row in rows] == ["7", "8"]
