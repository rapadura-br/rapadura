"""CEAP source: CSV bytes -> `rapadura.collections_ceap.v1.Expense` columns. Pure functional core, no I/O.

Format measured on the real files on 2026-12-18 (E01 arch-epic): UTF-8 with BOM, `;` separator, every field
quoted, 32 columns with the exact header below. Money uses a decimal point with 0 to 2 places (AD-28). On 2026-12-21
the source changed the sign of `vlrLiquido`, reordered rows and left some legislatures empty (AD-26, AD-29, AD-30).
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from typing import cast

EXPENSE_MESSAGE = "rapadura.collections_ceap.v1.Expense"
SOURCE_FILE_MESSAGE = "rapadura.collections_ceap.v1.SourceFile"

UTF8_BOM = b"\xef\xbb\xbf"

EXPECTED_HEADER: tuple[str, ...] = (
    "txNomeParlamentar",
    "cpf",
    "ideCadastro",
    "nuCarteiraParlamentar",
    "nuLegislatura",
    "sgUF",
    "sgPartido",
    "codLegislatura",
    "numSubCota",
    "txtDescricao",
    "numEspecificacaoSubCota",
    "txtDescricaoEspecificacao",
    "txtFornecedor",
    "txtCNPJCPF",
    "txtNumero",
    "indTipoDocumento",
    "datEmissao",
    "vlrDocumento",
    "vlrGlosa",
    "vlrLiquido",
    "numMes",
    "numAno",
    "numParcela",
    "txtPassageiro",
    "txtTrecho",
    "numLote",
    "numRessarcimento",
    "datPagamentoRestituicao",
    "vlrRestituicao",
    "nuDeputadoId",
    "ideDocumento",
    "urlDocumento",
)

# Leading zeros are dropped before the digit limit, which keeps int() far from its 4,300-digit guard; the range checks
# below decide the rest.
_MONEY = re.compile(r"-?0*([0-9]{1,20})(?:\.([0-9]{1,2}))?")
_INT = re.compile(r"-?0*[0-9]{1,12}")
_DATE = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2})(?:T[0-9]{2}:[0-9]{2}:[0-9]{2})?")
_INT32 = range(-(2**31), 2**31)
_INT64 = range(-(2**63), 2**63)
_FIELD_SEPARATOR = "\x1f"

# AD-28: subquotas whose net value has the sign of `vlrDocumento - vlrGlosa`; every other one has the opposite sign.
# 40 housing allowance complement, 996 official mission tickets, 998 SIGEPA tickets, 999 RPA tickets.
SAME_SIGN_SUBQUOTAS = frozenset({40, 996, 998, 999})
_SIGN_CHECK_MIN_ROWS = 100
_SIGN_CHECK_MAX_PERCENT = 10


class SchemaMismatch(ValueError):
    """The source file is not in the format the contract was built for (R-021). The job logs `schema_mismatch`."""

    def __init__(self, message: str, *, column: str | None = None, line: int | None = None) -> None:
        super().__init__(message)
        self.year: int | None = None  # set by the job, which knows the file
        self.column = column
        self.line = line


def to_cents(value: str, *, optional: bool, column: str = "") -> int | None:
    """Money text -> int64 cents with integer arithmetic only (AD-28). Empty -> None only when `optional`."""
    if value == "":
        if optional:
            return None
        raise SchemaMismatch(f"empty value in required money column {column}", column=column)
    match = _MONEY.fullmatch(value)
    if match is None:
        shown = value if len(value) <= 40 else f"{value[:40]}..."
        raise SchemaMismatch(f"money value {shown!r} in {column} is not in the accepted format", column=column)
    negative = value.startswith("-")
    whole, fraction = match.group(1), match.group(2) or ""
    cents = int(whole) * 100 + int(fraction.ljust(2, "0"))
    cents = -cents if negative else cents
    if cents not in _INT64:
        raise SchemaMismatch(f"money value in {column} does not fit int64 cents", column=column)
    return cents


def to_date(value: str, *, column: str = "") -> str | None:
    """`YYYY-MM-DD` or `YYYY-MM-DDTHH:MM:SS` -> `YYYY-MM-DD`; empty -> None (optional fields only)."""
    if value == "":
        return None
    match = _DATE.fullmatch(value)
    if match is None:
        raise SchemaMismatch(f"date value {value!r} in {column} is not in the accepted format", column=column)
    try:
        date.fromisoformat(match.group(1))
    except ValueError as error:
        raise SchemaMismatch(f"date value {value!r} in {column} is not a calendar date", column=column) from error
    return match.group(1)


def to_int32(value: str, *, column: str = "") -> int:
    number = None
    if _INT.fullmatch(value) is not None:
        digits = int(value.removeprefix("-").lstrip("0") or "0")
        number = -digits if value.startswith("-") else digits
    if number is None or number not in _INT32:
        shown = value if len(value) <= 40 else f"{value[:40]}..."
        raise SchemaMismatch(f"value {shown!r} in {column} is not an int32", column=column)
    return number


def record_digest(fields: Sequence[str]) -> str:
    """Lowercase hex SHA-256 of the fields joined by the unit separator, which no source field may contain."""
    return hashlib.sha256(_FIELD_SEPARATOR.join(fields).encode("utf-8")).hexdigest()


def _text(value: str, column: str) -> str:
    return value


def _int32(value: str, column: str) -> int:
    return to_int32(value, column=column)


def _optional_int32(value: str, column: str) -> int | None:
    return None if value == "" else to_int32(value, column=column)


def _required_money(value: str, column: str) -> int | None:
    return to_cents(value, optional=False, column=column)


def _optional_money(value: str, column: str) -> int | None:
    return to_cents(value, optional=True, column=column)


def _date(value: str, column: str) -> str | None:
    return to_date(value, column=column)


Converter = Callable[[str, str], object]

# Expense field -> (source column, converter), in contract order after the three derived fields.
# AD-27, INV-6: cpf and txtPassageiro have no entry, so they never reach the package; the raw CSV keeps them.
SOURCE_FIELDS: tuple[tuple[str, str, Converter], ...] = (
    ("deputy_name", "txNomeParlamentar", _text),
    ("deputy_registration_id", "ideCadastro", _text),
    ("parliamentary_card_number", "nuCarteiraParlamentar", _text),
    ("legislature_year", "nuLegislatura", _optional_int32),
    ("state", "sgUF", _text),
    ("party", "sgPartido", _text),
    ("legislature_code", "codLegislatura", _optional_int32),
    ("subquota_number", "numSubCota", _int32),
    ("subquota_description", "txtDescricao", _text),
    ("subquota_specification_number", "numEspecificacaoSubCota", _int32),
    ("subquota_specification_description", "txtDescricaoEspecificacao", _text),
    ("supplier_name", "txtFornecedor", _text),
    ("supplier_document", "txtCNPJCPF", _text),
    ("document_number", "txtNumero", _text),
    ("document_type", "indTipoDocumento", _int32),
    ("issue_date", "datEmissao", _date),
    ("document_value_cents", "vlrDocumento", _required_money),
    ("disallowed_value_cents", "vlrGlosa", _optional_money),
    ("net_value_cents", "vlrLiquido", _required_money),
    ("month", "numMes", _int32),
    ("year", "numAno", _int32),
    ("installment", "numParcela", _int32),
    ("route", "txtTrecho", _text),
    ("batch_number", "numLote", _text),
    ("refund_request_number", "numRessarcimento", _text),
    ("refund_payment_date", "datPagamentoRestituicao", _date),
    ("refund_value_cents", "vlrRestituicao", _optional_money),
    ("deputy_id", "nuDeputadoId", _text),
    ("document_id", "ideDocumento", _text),
    ("document_url", "urlDocumento", _text),
)

# AD-26: what tells one expense from another. Labels, net and refused values stay out: the source rewrites them.
KEY_FIELDS: tuple[str, ...] = (
    "subquota_number",
    "supplier_document",
    "document_number",
    "issue_date",
    "document_value_cents",
    "year",
    "installment",
    "route",
    "refund_payment_date",
    "deputy_id",
    "document_id",
)
# Order of the rows that share a digest: the other fields, the net value last because its sign is not stable.
_TIE_FIELDS: tuple[str, ...] = (
    *(name for name, _, _ in SOURCE_FIELDS if name not in KEY_FIELDS and name != "net_value_cents"),
    "net_value_cents",
)

EXPENSE_FIELDS: tuple[str, ...] = ("record_key", "raw_key", "source_line", *(name for name, _, _ in SOURCE_FIELDS))


@dataclass(frozen=True, slots=True)
class ParsedExpenses:
    """Column lists ready for `pyarrow.Table.from_pydict` with the `Expense` schema."""

    columns: dict[str, list[object]]
    row_count: int


def _decode(data: bytes) -> str:
    if not data.startswith(UTF8_BOM):
        raise SchemaMismatch("CEAP file does not start with the UTF-8 BOM")
    try:
        return data[len(UTF8_BOM) :].decode("utf-8")
    except UnicodeDecodeError as error:
        raise SchemaMismatch("CEAP file is not valid UTF-8") from error


def _check_header(header: Sequence[str]) -> None:
    if tuple(header) == EXPECTED_HEADER:
        return
    missing = [column for column in EXPECTED_HEADER if column not in header]
    if missing:
        raise SchemaMismatch(f"CEAP header has no column {missing[0]}", column=missing[0])
    added = [column for column in header if column not in EXPECTED_HEADER]
    if added:
        raise SchemaMismatch(f"CEAP header has an unexpected column {added[0]}", column=added[0])
    # Same names, but repeated or in another order.
    for position, expected in enumerate(EXPECTED_HEADER):
        if position >= len(header) or header[position] != expected:
            raise SchemaMismatch(f"CEAP header differs at column {expected}", column=expected)
    extra = header[len(EXPECTED_HEADER)]
    raise SchemaMismatch(f"CEAP header repeats column {extra}", column=extra)


def _checked_rows(text: str) -> Iterator[tuple[int, list[str]]]:
    # QUOTE_STRINGS makes the reader turn an unquoted field into a float or None, or fail on it: the source quotes
    # every field, so any of the three is a format change that strict mode alone would let through.
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=";", quoting=csv.QUOTE_STRINGS, strict=True)
    line = -1
    try:
        for line, row in enumerate(reader):
            if any(type(value) is not str for value in row):
                raise SchemaMismatch("CSV field without quotes" + (f" in line {line}" if line else " in the header"))
            yield line, row
    except (csv.Error, ValueError) as error:
        # The reader fails with ValueError on an unquoted field that is not a number.
        problem = "field without quotes" if isinstance(error, ValueError) else "syntax error"
        where = f"after line {line}" if line > 0 else "in the header"
        raise SchemaMismatch(f"CSV {problem} {where}", line=line + 1 if line >= 0 else None) from error


def _records(data: bytes) -> Iterator[tuple[int, list[str]]]:
    """Data rows with their line number, 1 = first. Checks BOM, encoding, quoting, header and field count."""
    text = _decode(data)
    if _FIELD_SEPARATOR in text:
        # Locate it before any row is handed on, so no digest is ever computed over an ambiguous join (AD-26).
        for line, row in _checked_rows(text):
            for column, value in zip(EXPECTED_HEADER, row, strict=False):
                if _FIELD_SEPARATOR in value:
                    raise SchemaMismatch(f"line {line} has U+001F in {column}", column=column, line=line or None)
    rows = _checked_rows(text)
    try:
        _, header = next(rows)
    except StopIteration as error:
        raise SchemaMismatch("CEAP file is empty") from error
    _check_header(header)
    for line, row in rows:
        if len(row) != len(EXPECTED_HEADER):
            raise SchemaMismatch(f"line {line} has {len(row)} fields, expected 32", line=line)
        yield line, row


def content_sha256(data: bytes) -> str:
    """Hash of a CEAP CSV that ignores the order of its rows and counts the repeated ones (AD-30)."""

    def digest(fields: Sequence[str]) -> bytes:
        return hashlib.sha256(_FIELD_SEPARATOR.join(fields).encode("utf-8")).digest()

    rows = sorted(digest(row) for _, row in _records(data))
    return hashlib.sha256(digest(EXPECTED_HEADER) + b"".join(rows)).hexdigest()


def _record_keys(columns: dict[str, list[object]]) -> list[object]:
    """`ceap:<digest>:<n>`; the content of the rows that share a digest decides `n`, not their file order (AD-26)."""
    groups: defaultdict[str, list[int]] = defaultdict(list)
    for position, values in enumerate(zip(*(columns[name] for name in KEY_FIELDS), strict=True)):
        groups[record_digest(["" if value is None else str(value) for value in values])].append(position)

    def tie_order(position: int) -> list[tuple[bool, object]]:
        # Nulls first. str compares by code point, which is also the order of its UTF-8 bytes.
        return [(value is not None, value) for value in (columns[name][position] for name in _TIE_FIELDS)]

    keys: list[object] = [None] * len(columns["source_line"])
    for digest, positions in groups.items():
        # sorted() is stable, so fully equal rows keep the order of their source lines.
        ordered = positions if len(positions) == 1 else sorted(positions, key=tie_order)
        for n, position in enumerate(ordered):
            keys[position] = f"ceap:{digest}:{n}"
    return keys


def _check_net_value_sign(columns: dict[str, list[object]]) -> None:
    """Stop when the source changes what `vlrLiquido` means: the format alone does not show it (AD-28)."""
    checked: Counter[int] = Counter()
    unexpected: Counter[int] = Counter()
    names = ("subquota_number", "document_value_cents", "disallowed_value_cents", "net_value_cents")
    values = cast("list[list[int]]", [columns[name] for name in names])
    for subquota, document, disallowed, net in zip(*values, strict=True):
        due = document - (disallowed or 0)
        if due <= 0:
            continue
        checked[subquota] += 1
        unexpected[subquota] += net != (due if subquota in SAME_SIGN_SUBQUOTAS else -due)
    for subquota, count in sorted(checked.items()):
        if count >= _SIGN_CHECK_MIN_ROWS and unexpected[subquota] * 100 > count * _SIGN_CHECK_MAX_PERCENT:
            raise SchemaMismatch(
                f"vlrLiquido of subquota {subquota} is not the expected one in {unexpected[subquota]} of {count} rows",
                column="vlrLiquido",
            )


def parse_expenses(data: bytes, raw_key: str, year: int) -> ParsedExpenses:
    """Parse the CEAP CSV of `year` into `Expense` columns, dropping `cpf` and `txtPassageiro` (AD-27)."""
    index = {column: position for position, column in enumerate(EXPECTED_HEADER)}
    plan = [(name, index[column], column, convert) for name, column, convert in SOURCE_FIELDS]
    columns: dict[str, list[object]] = {name: [] for name in EXPENSE_FIELDS}
    line = 0
    for line, row in _records(data):
        columns["raw_key"].append(raw_key)
        columns["source_line"].append(line)
        for name, position, column, convert in plan:
            try:
                columns[name].append(convert(row[position], column))
            except SchemaMismatch as error:
                error.line = line
                raise
        # `n` counts per file, so a key is unique in the package only while each file keeps to its own year.
        if columns["year"][-1] != year:
            raise SchemaMismatch(f"line {line} is not of the year {year}", column="numAno", line=line)
    _check_net_value_sign(columns)
    columns["record_key"] = _record_keys(columns)
    return ParsedExpenses(columns=columns, row_count=line)
