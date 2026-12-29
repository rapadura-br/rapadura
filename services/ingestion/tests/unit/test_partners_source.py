"""The Receita folder listing and partner lines, with made-up people (LS-REQ-01, 02, 05, 16)."""

import io

import pytest

from rapadura_ingestion.person_keys import PersonKeys
from rapadura_ingestion.sources.ceap import SchemaMismatch
from rapadura_ingestion.sources.partners import FILE_NAMES, latest_month, parse_partners, partner_files
from tests.receita import csv_line, listing

pytestmark = [pytest.mark.unit, pytest.mark.p0]

KEYS = PersonKeys("test-only-" * 4)
ENTRIES = [(name, 10, '"e"') for name in FILE_NAMES]


def _parse(data: bytes, roots: set[str]) -> object:
    return parse_partners(io.BytesIO(data), "Socios0.zip", roots, KEYS)


def test_the_newest_month_wins_over_other_entries() -> None:
    entries = [("2026-11/", 0, ""), ("2026-12/", 0, ""), ("2026-13/", 0, ""), ("cnpj.tar.gz", 5, '"e"')]
    assert latest_month(listing("CNPJ/", entries)) == "2026-12"


def test_the_ten_files_come_in_order() -> None:
    found = partner_files(listing("2026-12/", [*reversed(ENTRIES), ("Empresas0.zip", 7, '"e"')]))
    assert [file.name for file in found] == list(FILE_NAMES)
    assert (found[0].size_bytes, found[0].etag) == (10, '"e"')


@pytest.mark.parametrize(
    "entries",
    [
        ENTRIES[:-1],
        [*ENTRIES, ("Socios10.zip", 10, '"e"')],
        [*ENTRIES, ENTRIES[0]],
        [*ENTRIES[:-1], ("Socios9.zip", 0, '"e"')],
        [*ENTRIES[:-1], ("Socios9.zip", 10, "")],
    ],
    ids=["missing", "extra", "repeated", "empty", "no-etag"],
)
def test_any_other_set_of_files_is_refused(entries: list[tuple[str, int, str]]) -> None:
    with pytest.raises(SchemaMismatch):
        partner_files(listing("2026-12/", entries))


@pytest.mark.parametrize(
    "data", [b"<html>", b"\xff\xfe<", b'<!DOCTYPE a [<!ENTITY b "c">]><a>&b;</a>', b"<a/>"], ids=str
)
def test_an_unexpected_listing_is_refused(data: bytes) -> None:
    with pytest.raises(SchemaMismatch):
        latest_month(data)


def test_only_people_of_the_wanted_companies_are_kept() -> None:
    data = b"".join(
        [
            csv_line("11111111", name="PESSOA FORA"),
            csv_line("22222222", name="JOSÉ SINTÉTICO", digits="123456", role="49", since="20200131"),
            csv_line("33333333", kind="1", name="HOLDING SINTETICA", document="44444444000199"),
            csv_line("22222222", name="ANA SINTETICA", since="0"),
        ]
    )
    parsed = parse_partners(io.BytesIO(data), "Socios0.zip", {"22222222", "33333333"}, KEYS)
    assert (parsed.row_count, parsed.roots_found) == (4, {"22222222", "33333333"})
    assert parsed.rows[0] == {
        "company_root": "22222222",
        "partner_name": "JOSÉ SINTÉTICO",
        "name_key": KEYS.name_key("JOSE SINTETICO"),
        "person_key": KEYS.person_key("JOSE SINTETICO", "123456"),
        "qualification_code": "49",
        "start_date": "2020-01-31",
        "source_file": "Socios0.zip",
        "source_line": 2,
    }
    assert [(row["source_line"], row["start_date"]) for row in parsed.rows[1:]] == [(4, None)]


@pytest.mark.parametrize(
    "line",
    [
        b'"22222222";"2";"PESSOA SECRETA"\r\n',
        csv_line("2222", name="PESSOA SECRETA"),
        csv_line("22222222", name="PESSOA SECRETA", kind="9"),
        csv_line("22222222", name="PESSOA SECRETA", document="PESSOA SECRETA"),
        csv_line("22222222", name="PESSOA SECRETA", role="PESSOA SECRETA"),
        csv_line("22222222", name="PESSOA SECRETA", since="20201345"),
        csv_line("22222222", name="123"),
        b'"22222222";"2";"PESSOA "SECRETA";\r\n',
        b"",
    ],
    ids=["columns", "root", "kind", "mask", "role", "date", "name", "csv", "empty"],
)
def test_a_changed_format_stops_without_naming_anyone(line: bytes) -> None:
    with pytest.raises(SchemaMismatch) as refused:
        _parse(line, {"22222222"})
    assert "SECRETA" not in str(refused.value)
    assert refused.value.__suppress_context__ or refused.value.__context__ is None
