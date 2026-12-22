"""CEAP parser core: money (P1-011, AD-28), dates, record key (AD-26) and personal data (AD-27)."""

import hashlib
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from rapadura_ingestion.sources import ceap
from rapadura_ingestion.sources.ceap import (
    EXPECTED_HEADER,
    EXPENSE_FIELDS,
    UTF8_BOM,
    ParsedExpenses,
    SchemaMismatch,
    content_sha256,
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
    numbers["numAno"] = "2024"
    return list({**numbers, **overrides}.values())


def _keys(*rows: list[str]) -> list[str]:
    return [str(key) for key in parse_expenses(_csv(*rows), RAW_KEY, 2024).columns["record_key"]]


@pytest.fixture
def parsed_2024(ceap_fixture_dir: Path) -> ParsedExpenses:
    return parse_expenses((ceap_fixture_dir / "Ano-2024.csv").read_bytes(), RAW_KEY, 2024)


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
def test_record_key_hashes_the_11_identity_values_as_published() -> None:
    row = _row(
        numSubCota="3",
        txtCNPJCPF="11.222.333/0001-81",
        txtNumero=" x ",
        datEmissao="2024-02-07T00:00:00",
        vlrDocumento="49.9",
        numParcela="0",
        txtTrecho="BSB/GRU",
        nuDeputadoId="77",
        ideDocumento="88",
    )
    expected = "\x1f".join(
        ["3", "11.222.333/0001-81", " x ", "2024-02-07", "4990", "2024", "0", "BSB/GRU", "", "77", "88"]
    )
    digest = hashlib.sha256(expected.encode()).hexdigest()
    assert _keys(row) == [f"ceap:{digest}:0"]


@pytest.mark.p0
@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"vlrDocumento": "49.00", "vlrLiquido": "-49.0"}, id="money-format-and-net-sign"),
        pytest.param({"datEmissao": "2024-02-07"}, id="date-format"),
        pytest.param({"txtFornecedor": "OUTRO NOME", "txtDescricao": "OUTRA"}, id="labels"),
        pytest.param({"nuLegislatura": "", "codLegislatura": ""}, id="legislature"),
        pytest.param({"numMes": "2", "vlrGlosa": "1.0", "urlDocumento": "https://example.org"}, id="other-fields"),
        pytest.param({"cpf": "456", "txtPassageiro": "B"}, id="personal-data"),
    ],
)
def test_record_key_survives_what_does_not_identify_the_expense(change: dict[str, str]) -> None:
    base = {"vlrDocumento": "49", "vlrLiquido": "49", "datEmissao": "2024-02-07T00:00:00", "cpf": "123"}
    assert _keys(_row(**{**base, **change})) == _keys(_row(**base))


@pytest.mark.p0
@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("numSubCota", "2"),
        ("txtCNPJCPF", "x"),
        ("txtNumero", "x"),
        ("datEmissao", "2024-01-01"),
        ("vlrDocumento", "-1"),
        ("numParcela", "2"),
        ("txtTrecho", "x"),
        ("datPagamentoRestituicao", "2024-01-01"),
        ("nuDeputadoId", "2"),
        ("ideDocumento", "2"),
    ],
)
def test_record_key_changes_with_each_identity_column(column: str, value: str) -> None:
    assert _keys(_row(**{column: value})) != _keys(_row())


@pytest.mark.p0
def test_rows_that_share_a_digest_are_numbered_by_content_not_by_file_order() -> None:
    # Null refused value first, then 2 before 10 (as numbers)
    rows = [_row(vlrGlosa=refused, vlrLiquido="9") for refused in ("10", "", "2")]
    assert [key.rsplit(":", 1)[1] for key in _keys(*rows)] == ["2", "0", "1"]
    assert [key.rsplit(":", 1)[1] for key in _keys(*reversed(rows))] == ["1", "0", "2"]
    assert len({key.rsplit(":", 1)[0] for key in _keys(*rows)}) == 1


@pytest.mark.p0
def test_the_net_value_decides_last_so_a_sign_change_keeps_the_numbers() -> None:
    # Month and net value in opposite orders: month decides, so flipping the net sign and the file order changes nothing
    before = [_row(numMes=month, vlrLiquido=net) for month, net in (("1", "9"), ("2", "5"))]
    after = [_row(numMes=month, vlrLiquido=net) for month, net in (("2", "-5"), ("1", "-9"))]
    assert dict(zip(("1", "2"), _keys(*before), strict=True)) == dict(zip(("2", "1"), _keys(*after), strict=True))


@pytest.mark.p0
def test_rows_equal_in_every_published_field_follow_their_source_lines() -> None:
    keys = _keys(_row(cpf="1"), _row(cpf="2"), _row(cpf="3"))
    assert [key.rsplit(":", 1)[1] for key in keys] == ["0", "1", "2"]


def test_a_row_of_another_year_is_a_schema_mismatch() -> None:
    # The counter restarts in each file: the same row in two files would repeat its key
    with pytest.raises(SchemaMismatch) as rejected:
        parse_expenses(_csv(_row(), _row(numAno="2023")), RAW_KEY, 2024)
    assert (rejected.value.line, rejected.value.column) == (2, "numAno")


def test_the_hash_separator_inside_a_field_is_a_schema_mismatch_before_any_digest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data = _csv(_row(), _row(), _row(txtNumero="a\x1fb"))
    digests: list[object] = []
    real = ceap.hashlib.sha256
    monkeypatch.setattr(ceap.hashlib, "sha256", lambda *args: digests.append(args) or real(*args))
    for read in (content_sha256, lambda data: parse_expenses(data, RAW_KEY, 2024)):
        with pytest.raises(SchemaMismatch) as rejected:
            read(data)
        assert (rejected.value.line, rejected.value.column) == (3, "txtNumero")
    assert digests == []


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(_csv(_row()).replace(b'"1";', b"1;", 1), id="number-without-quotes"),
        pytest.param(_csv(_row()).replace(b'"";', b";", 1), id="empty-without-quotes"),
        pytest.param(_csv(_row()).replace(b'"";', b'AC"ME;', 1), id="text-with-a-stray-quote"),
        pytest.param(_csv().replace(b'"cpf"', b"cpf", 1), id="header"),
    ],
)
def test_a_field_without_quotes_is_a_schema_mismatch(data: bytes) -> None:
    for read in (content_sha256, lambda data: parse_expenses(data, RAW_KEY, 2024)):
        with pytest.raises(SchemaMismatch, match=r"quotes|syntax"):
            read(data)


def test_an_empty_legislature_is_null() -> None:
    parsed = parse_expenses(_csv(_row(nuLegislatura="", codLegislatura="")), RAW_KEY, 2024)
    assert (parsed.columns["legislature_year"], parsed.columns["legislature_code"]) == ([None], [None])


@pytest.mark.p0
def test_content_hash_ignores_row_order_and_counts_repeated_rows() -> None:
    a, b = _row(txtNumero="a"), _row(txtNumero="b")
    fields = [hashlib.sha256("\x1f".join(row).encode()).digest() for row in (a, b, b)]
    header = hashlib.sha256("\x1f".join(EXPECTED_HEADER).encode()).digest()
    expected = hashlib.sha256(header + b"".join(sorted(fields))).hexdigest()

    assert content_sha256(_csv(a, b, b)) == content_sha256(_csv(b, a, b)) == expected
    assert content_sha256(_csv(a, a, b)) != expected
    assert content_sha256(_csv(a, b)) != expected
    # Personal data stays out of the package, but a change in it is a new source file
    assert content_sha256(_csv(a, b, _row(txtNumero="b", cpf="1"))) != expected


def _signed(count: int, wrong: int, subquota: str = "3", refused: str = "1") -> bytes:
    """`count` rows of 10.00 minus `refused`, `wrong` of them with the sign the subquota should not have."""
    due = 10 - int(refused or 0)
    expected = due if subquota in ("40", "996", "998", "999") else -due
    nets = [-expected] * wrong + [expected] * (count - wrong)
    return _csv(*(_row(numSubCota=subquota, vlrDocumento="10", vlrGlosa=refused, vlrLiquido=str(net)) for net in nets))


@pytest.mark.p1
@pytest.mark.parametrize("subquota", ["3", "40", "996", "998", "999"])
@pytest.mark.parametrize("refused", ["1", ""])
def test_a_changed_net_value_sign_is_a_schema_mismatch(subquota: str, refused: str) -> None:
    assert parse_expenses(_signed(100, 10, subquota, refused), RAW_KEY, 2024).row_count == 100
    with pytest.raises(SchemaMismatch, match=f"subquota {subquota} .* 11 of 100") as rejected:
        parse_expenses(_signed(100, 11, subquota, refused), RAW_KEY, 2024)
    assert rejected.value.column == "vlrLiquido"


@pytest.mark.p1
def test_a_wrong_net_value_with_the_right_sign_counts_too() -> None:
    rows = [_row(numSubCota="3", vlrDocumento="10", vlrGlosa="1", vlrLiquido=net) for net in ["-8"] * 11 + ["-9"] * 89]
    with pytest.raises(SchemaMismatch, match=r"subquota 3 .* 11 of 100"):
        parse_expenses(_csv(*rows), RAW_KEY, 2024)


@pytest.mark.p1
def test_each_subquota_is_checked_on_its_own() -> None:
    # 11 bad rows of subquota 3 stay bad next to 1,000 good rows of subquota 10; rows due 0 are not counted
    bad = [_row(numSubCota="3", vlrDocumento="10", vlrLiquido=net) for net in ["10"] * 11 + ["-10"] * 89]
    good = [_row(numSubCota="10", vlrDocumento="10", vlrLiquido="-10") for _ in range(1000)]
    nothing_due = [_row(numSubCota="3", vlrDocumento="10", vlrGlosa="10", vlrLiquido="0") for _ in range(500)]
    with pytest.raises(SchemaMismatch, match=r"subquota 3 .* 11 of 100"):
        parse_expenses(_csv(*bad, *good, *nothing_due), RAW_KEY, 2024)


@pytest.mark.p1
def test_the_sign_check_needs_100_rows_with_a_positive_value() -> None:
    assert parse_expenses(_signed(99, 99), RAW_KEY, 2024).row_count == 99
    credits = [_row(numSubCota="11", vlrDocumento="-5", vlrLiquido="-5") for _ in range(100)]
    assert parse_expenses(_csv(*credits), RAW_KEY, 2024).columns["net_value_cents"] == [-500] * 100


@pytest.mark.p1
def test_money_outside_int64_cents_is_a_schema_mismatch() -> None:
    assert to_cents("92233720368547758.07", optional=False) == 2**63 - 1
    assert to_cents("-92233720368547758.08", optional=False) == -(2**63)
    for text in ("92233720368547758.08", "-92233720368547758.09"):
        with pytest.raises(SchemaMismatch, match="int64"):
            to_cents(text, optional=False, column="vlrDocumento")
    for text in ("9" * 5000, "1" + "0" * 20):
        with pytest.raises(SchemaMismatch, match="vlrDocumento"):
            to_cents(text, optional=False, column="vlrDocumento")
    with pytest.raises(SchemaMismatch, match="numAno"):
        to_int32("1" * 5000, column="numAno")


@pytest.mark.p1
def test_leading_zeros_are_valid_however_many() -> None:
    # AD-28 accepts the digits as written; padding alone is not a new format
    assert to_cents("0" * 5000 + "1467.5", optional=False) == 146750
    assert to_cents("-000000000000000000000001", optional=False) == -100
    assert to_int32("0" * 5000 + "2026") == 2026
    assert to_int32("-0007") == -7
    with pytest.raises(SchemaMismatch):
        to_int32("2147483648")
    assert to_int32("-2147483648") == -(2**31)


def test_source_text_and_line_numbers_are_kept(parsed_2024: ParsedExpenses) -> None:
    assert parsed_2024.columns["source_line"] == [1, 2, 3, 4, 5, 6, 7]
    assert parsed_2024.columns["supplier_document"][3] == "123.456.789/09  -"
    assert parsed_2024.columns["deputy_registration_id"][0] == ""
    assert parsed_2024.columns["issue_date"][4] is None
    assert parsed_2024.columns["disallowed_value_cents"][6] is None
    assert parsed_2024.columns["net_value_cents"][6] == -106367
    assert parsed_2024.columns["refund_payment_date"][5] == "2024-12-19"


def test_quoted_line_breaks_stay_inside_one_row() -> None:
    parsed = parse_expenses(_csv(_row(txtFornecedor="A\nB"), _row()), RAW_KEY, 2024)
    assert parsed.row_count == 2
    assert parsed.columns["supplier_name"] == ["A\nB", ""]


@pytest.mark.p0
def test_deputy_cpf_and_passenger_name_are_dropped() -> None:
    parsed = parse_expenses(_csv(_row(cpf="11122233344", txtPassageiro="PASSENGER NAME")), RAW_KEY, 2024)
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
        parse_expenses(data, RAW_KEY, 2024)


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
        parse_expenses(_csv(header=header), RAW_KEY, 2024)
    assert rejected.value.column == column


def test_a_bad_value_reports_its_line_and_column() -> None:
    with pytest.raises(SchemaMismatch) as rejected:
        parse_expenses(_csv(_row(), _row(vlrLiquido="1,50")), RAW_KEY, 2024)
    assert (rejected.value.line, rejected.value.column) == (2, "vlrLiquido")
