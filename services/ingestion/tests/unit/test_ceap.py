"""CEAP parser core: money (P1-011, AD-28), dates, record key (AD-26) and personal data (AD-27)."""

import hashlib
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from rapadura_ingestion.sources.ceap import (
    EXPECTED_HEADER,
    EXPENSE_FIELDS,
    UTF8_BOM,
    ParsedExpenses,
    SchemaMismatch,
    parse_expenses,
    to_cents,
    to_date,
    to_int32,
)

pytestmark = pytest.mark.unit

RAW_KEY = f"rapadura-raw/ceap/{'a' * 64}.csv"


def _csv(*rows: list[str], header: tuple[str, ...] = EXPECTED_HEADER) -> bytes:
    lines = [";".join(f'"{value}"' for value in row) for row in (header, *rows)]
    return UTF8_BOM + ("\n".join(lines) + "\n").encode()


def _row(**overrides: str) -> list[str]:
    numbers = dict.fromkeys(EXPECTED_HEADER, "")
    for column in (
        "nuLegislatura",
        "codLegislatura",
        "numSubCota",
        "numEspecificacaoSubCota",
        "indTipoDocumento",
        "vlrDocumento",
        "vlrLiquido",
        "numMes",
        "numAno",
        "numParcela",
    ):
        numbers[column] = "1"
    return list({**numbers, **overrides}.values())


@pytest.fixture
def parsed_2024(ceap_fixture_dir: Path) -> ParsedExpenses:
    return parse_expenses((ceap_fixture_dir / "Ano-2024.csv").read_bytes(), RAW_KEY)


@pytest.mark.p1
@pytest.mark.parametrize(
    ("text", "cents"),
    [("49.9", 4990), ("-3393.53", -339353), ("0", 0), ("0.07", 7), ("-0.5", -50), ("1682", 168200)],
)
def test_money_becomes_integer_cents(text: str, cents: int) -> None:
    assert to_cents(text, optional=False) == cents


@pytest.mark.p1
def test_empty_money_is_null_only_in_an_optional_column() -> None:
    assert to_cents("", optional=True, column="vlrGlosa") is None
    with pytest.raises(SchemaMismatch, match="vlrLiquido"):
        to_cents("", optional=False, column="vlrLiquido")


@pytest.mark.p1
@pytest.mark.parametrize("text", ["1,50", "1.234,56", "1.505", "1.", ".5", "+1", " 1", "1e3", "1\n", "\u0661"])
def test_money_in_another_format_is_a_schema_mismatch(text: str) -> None:
    with pytest.raises(SchemaMismatch) as rejected:
        to_cents(text, optional=True, column="vlrGlosa")
    assert rejected.value.column == "vlrGlosa"


@settings(derandomize=True)
@given(st.integers(min_value=-(10**15), max_value=10**15))
def test_money_round_trips_without_loss(cents: int) -> None:
    sign = "-" if cents < 0 else ""
    text = f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"
    assert to_cents(text, optional=False) == cents


def test_dates_lose_the_time_part_and_empty_is_null() -> None:
    assert to_date("2024-02-07T00:00:00") == "2024-02-07"
    assert to_date("") is None


@pytest.mark.parametrize("text", ["07/02/2024", "2024-02-30T00:00:00", "2024-2-7"])
def test_other_date_formats_are_a_schema_mismatch(text: str) -> None:
    with pytest.raises(SchemaMismatch, match="datEmissao"):
        to_date(text, column="datEmissao")


@pytest.mark.parametrize("text", ["", "1.0", "x", "2147483648"])
def test_values_that_are_not_int32_are_a_schema_mismatch(text: str) -> None:
    with pytest.raises(SchemaMismatch, match="numMes"):
        to_int32(text, column="numMes")


@pytest.mark.p0
def test_identical_rows_get_consecutive_record_keys(parsed_2024: ParsedExpenses) -> None:
    # Given the fixture year whose data lines 2 and 3 are identical
    keys = [str(key) for key in parsed_2024.columns["record_key"]]

    # Then they share the digest and differ only in the counter, and every key is unique
    digest = keys[1].removesuffix(":0")
    assert keys[2] == f"{digest}:1"
    assert len(set(keys)) == parsed_2024.row_count == 7


@pytest.mark.p0
def test_record_key_hashes_the_30_published_fields_without_trimming() -> None:
    # Given two rows that differ only in the personal data left out of the package (AD-26, AD-27)
    rows = [_row(cpf=cpf, txtPassageiro=name, txtNumero=" x ") for cpf, name in (("123", "A"), ("456", "B"))]
    parsed = parse_expenses(_csv(*rows), RAW_KEY)

    # Then the digest ignores that data and the counter keeps the keys apart
    published = [v for c, v in zip(EXPECTED_HEADER, rows[0], strict=True) if c not in ("cpf", "txtPassageiro")]
    assert len(published) == 30
    expected = hashlib.sha256("\x1f".join(published).encode()).hexdigest()
    assert parsed.columns["record_key"] == [f"ceap:{expected}:0", f"ceap:{expected}:1"]


def test_source_text_and_line_numbers_are_kept(parsed_2024: ParsedExpenses) -> None:
    assert parsed_2024.columns["source_line"] == [1, 2, 3, 4, 5, 6, 7]
    assert parsed_2024.columns["supplier_document"][3] == "123.456.789/09  -"
    assert parsed_2024.columns["deputy_registration_id"][0] == ""
    assert parsed_2024.columns["issue_date"][4] is None
    assert parsed_2024.columns["disallowed_value_cents"][6] is None
    assert parsed_2024.columns["net_value_cents"][6] == -106367
    assert parsed_2024.columns["refund_payment_date"][5] == "2024-12-19"


def test_quoted_line_breaks_stay_inside_one_row() -> None:
    parsed = parse_expenses(_csv(_row(txtFornecedor="A\nB"), _row()), RAW_KEY)
    assert parsed.row_count == 2
    assert parsed.columns["supplier_name"] == ["A\nB", ""]


@pytest.mark.p0
def test_deputy_cpf_and_passenger_name_are_dropped() -> None:
    parsed = parse_expenses(_csv(_row(cpf="11122233344", txtPassageiro="PASSENGER NAME")), RAW_KEY)
    assert tuple(parsed.columns) == EXPENSE_FIELDS
    values = [value for column in parsed.columns.values() for value in column]
    assert "11122233344" not in values
    assert "PASSENGER NAME" not in values


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "BOM"),
        (UTF8_BOM, "empty"),
        (UTF8_BOM + b"\xff\xfe", "UTF-8"),
        (_csv(header=EXPECTED_HEADER[:-1]), "urlDocumento"),
        (_csv(header=(*EXPECTED_HEADER, "novaColuna")), "novaColuna"),
        (_csv(header=(EXPECTED_HEADER[1], EXPECTED_HEADER[0], *EXPECTED_HEADER[2:])), "differs at column txNome"),
        (_csv(header=(*EXPECTED_HEADER, "cpf")), "repeats column cpf"),
        (_csv(["only", "two"]), "2 fields"),
        (UTF8_BOM + b'"txNomeParlamentar"x;"cpf"\n', "syntax error in the header"),
        (_csv() + b'"unterminated', "CSV syntax"),
    ],
)
def test_another_file_format_is_a_schema_mismatch(data: bytes, message: str) -> None:
    with pytest.raises(SchemaMismatch, match=message):
        parse_expenses(data, RAW_KEY)


@pytest.mark.p1
@pytest.mark.parametrize(
    ("header", "column"),
    [
        (EXPECTED_HEADER[:5] + EXPECTED_HEADER[6:], EXPECTED_HEADER[5]),
        ((*EXPECTED_HEADER[:5], "novaColuna", *EXPECTED_HEADER[5:]), "novaColuna"),
    ],
)
def test_a_changed_header_names_the_missing_or_the_added_column(header: tuple[str, ...], column: str) -> None:
    with pytest.raises(SchemaMismatch) as rejected:
        parse_expenses(_csv(header=header), RAW_KEY)
    assert rejected.value.column == column


def test_a_bad_value_reports_its_line_and_column() -> None:
    with pytest.raises(SchemaMismatch) as rejected:
        parse_expenses(_csv(_row(), _row(vlrLiquido="1,50")), RAW_KEY)
    assert (rejected.value.line, rejected.value.column) == (2, "vlrLiquido")
