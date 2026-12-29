"""Deputies and donations files, with made-up people (LS-REQ-07, 16, 21, 22)."""

import io

import pytest

from rapadura_ingestion.person_keys import PersonKeys
from rapadura_ingestion.sources.ceap import SchemaMismatch
from rapadura_ingestion.sources.donations import ParsedDonations, parse_civil_names, parse_donations
from tests.tse import deputies_file, donation, donations_file

pytestmark = [pytest.mark.unit, pytest.mark.p0]

KEYS = PersonKeys("test-only-" * 4)
DEPUTIES = {("RUI SINTETICO DA SILVA", "SP"): {"7"}, ("ANA SINTETICA", "RJ"): {"8"}}


def _parse(*lines: dict[str, str], deputies: dict[tuple[str, str], set[str]] | None = None) -> ParsedDonations:
    return parse_donations(io.BytesIO(donations_file(*lines)), 2026, deputies or DEPUTIES, KEYS)


def test_the_civil_names_come_by_deputy_id() -> None:
    content = deputies_file({"7": "Rui Sintético da Silva", "9": ""})
    assert parse_civil_names(io.BytesIO(content)) == ({"7": "RUI SINTETICO DA SILVA"}, 2)


def test_a_donation_in_money_to_a_deputy_is_kept_without_the_document() -> None:
    parsed = _parse(donation(SG_UF="BA"), donation())
    assert parsed.rows == [
        {
            "deputy_registration_id": "7",
            "election_year": 2026,
            "state": "SP",
            "office": "Deputado Federal",
            "candidate_id": "250001",
            "receipt_id": "9001",
            "donor_name": "DORA SINTÉTICA",
            "name_key": KEYS.name_key("DORA SINTETICA"),
            "person_key": KEYS.person_key("DORA SINTETICA", "123456"),
            "value_cents": 150050,
            "donated_on": "2026-09-15",
            "source_line": 3,
        }
    ]
    assert (parsed.row_count, parsed.matched, parsed.ambiguous) == (2, {"7"}, frozenset())


@pytest.mark.parametrize(
    "changes",
    [
        {"DS_NATUREZA_RECEITA": "ESTIMÁVEL"},
        {"DS_ORIGEM_RECEITA": "Recursos próprios"},
        {"DS_ORIGEM_RECEITA": "Recursos de partido político"},
        {"NR_CPF_CNPJ_DOADOR": "22222222000191"},
        {"NR_CPF_CNPJ_DOADOR": "-9"},
        {"NM_CANDIDATO": "RUI SINTETICO"},
        {"SG_UF": "RJ"},
    ],
    ids=["in-kind", "own", "party", "company", "no-document", "another-name", "another-state"],
)
def test_other_income_and_other_candidates_are_left_out(changes: dict[str, str]) -> None:
    parsed = _parse(donation(SG_UF="BA"), donation(**changes))
    assert parsed.rows == []


def test_two_candidates_with_the_name_leave_the_deputy_out() -> None:
    namesake = donation(SQ_CANDIDATO="250002", SQ_RECEITA="9002", DS_ORIGEM_RECEITA="Recursos próprios")
    parsed = _parse(donation(), namesake)
    assert (parsed.rows, parsed.matched, parsed.ambiguous) == ([], frozenset(), {"7"})


def test_a_candidate_who_changed_office_is_one_person() -> None:
    cpf = {"NR_CPF_CANDIDATO": "00099999900"}
    parsed = _parse(donation(**cpf), donation(SQ_CANDIDATO="250002", SQ_RECEITA="9002", DS_CARGO="Senador", **cpf))
    assert [row["office"] for row in parsed.rows] == ["Deputado Federal", "Senador"]
    assert "00099999900" not in str(parsed)


def test_two_deputies_with_the_name_and_state_are_left_out() -> None:
    parsed = _parse(donation(), deputies={("RUI SINTETICO DA SILVA", "SP"): {"7", "8"}})
    assert (parsed.rows, parsed.ambiguous) == ([], {"7", "8"})


@pytest.mark.parametrize(("value", "cents"), [("0,01", 1), ("10", 1000), ("10,5", 1050), ("1234567,89", 123456789)])
def test_values_become_cents(value: str, cents: int) -> None:
    assert _parse(donation(VR_RECEITA=value)).rows[0]["value_cents"] == cents


@pytest.mark.parametrize(
    ("changes", "column"),
    [
        ({"VR_RECEITA": "SECRETA"}, "VR_RECEITA"),
        ({"VR_RECEITA": "1.500,00"}, "VR_RECEITA"),
        ({"DT_RECEITA": "2026-09-15"}, "DT_RECEITA"),
        ({"NM_DOADOR_RFB": "#NULO#", "NM_DOADOR": "#NE#"}, "NM_DOADOR"),
        ({"NM_DOADOR_RFB": "123"}, "NM_DOADOR_RFB"),
        ({"SQ_RECEITA": "-1"}, "SQ_RECEITA"),
        ({"SQ_CANDIDATO": "-1"}, "SQ_CANDIDATO"),
        ({"AA_ELEICAO": "2022"}, "AA_ELEICAO"),
        ({"DS_NATUREZA_RECEITA": "SECRETA"}, "DS_NATUREZA_RECEITA"),
    ],
)
def test_a_changed_format_stops_without_naming_anyone(changes: dict[str, str], column: str) -> None:
    with pytest.raises(SchemaMismatch) as refused:
        _parse(donation(**changes))
    assert "SECRETA" not in str(refused.value)
    assert (refused.value.column, refused.value.line) == (column, 2)


def test_without_a_name_in_the_receita_register_the_campaign_one_is_used() -> None:
    (row,) = _parse(donation(NM_DOADOR_RFB="#NULO#", NM_DOADOR="Dora Sintética")).rows
    assert (row["donor_name"], row["name_key"]) == ("Dora Sintética", KEYS.name_key("DORA SINTETICA"))


def test_a_repeated_receipt_is_refused() -> None:
    with pytest.raises(SchemaMismatch, match="repeat a receipt"):
        _parse(donation(), donation())


@pytest.mark.parametrize(
    "content",
    [b"", b'"a";"b"\n"1";"2"\n', donations_file(), donations_file(donation())[:-20] + b"\n"],
    ids=["empty", "columns", "nobody", "cut"],
)
def test_an_unexpected_donations_file_is_refused(content: bytes) -> None:
    with pytest.raises(SchemaMismatch):
        parse_donations(io.BytesIO(content), 2026, DEPUTIES, KEYS)


@pytest.mark.parametrize("content", [b"<html>", deputies_file({"x": "SECRETA"})], ids=["columns", "address"])
def test_an_unexpected_deputies_file_is_refused(content: bytes) -> None:
    with pytest.raises(SchemaMismatch) as refused:
        parse_civil_names(io.BytesIO(content))
    assert "SECRETA" not in str(refused.value)
