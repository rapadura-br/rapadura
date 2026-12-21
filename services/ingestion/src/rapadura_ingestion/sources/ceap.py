"""CEAP source: CSV bytes -> `rapadura.collections_ceap.v1.Expense` columns. Pure functional core, no I/O.

Format measured on the real files on 2026-12-18 (E01 arch-epic): UTF-8 with BOM, `;` separator, every field
quoted, 32 columns with the exact header below. Money uses a decimal point with 0 to 2 places (AD-28).
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date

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

# AD-27, INV-6: these source columns never reach the package; the raw CSV keeps them.
PERSONAL_DATA_COLUMNS = frozenset({"cpf", "txtPassageiro"})

_MONEY = re.compile(r"-?[0-9]+(?:\.[0-9]{1,2})?")
_INT = re.compile(r"-?[0-9]+")
_DATE = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2})(?:T[0-9]{2}:[0-9]{2}:[0-9]{2})?")
_INT32 = range(-(2**31), 2**31)
_FIELD_SEPARATOR = "\x1f"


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
    if not _MONEY.fullmatch(value):
        raise SchemaMismatch(f"money value {value!r} in {column} is not in the accepted format", column=column)
    negative = value.startswith("-")
    whole, _, fraction = value.removeprefix("-").partition(".")
    cents = int(whole) * 100 + int(fraction.ljust(2, "0"))
    return -cents if negative else cents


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
    if not _INT.fullmatch(value) or int(value) not in _INT32:
        raise SchemaMismatch(f"value {value!r} in {column} is not an int32", column=column)
    return int(value)


def record_digest(fields: Sequence[str]) -> str:
    """Lowercase hex SHA-256 of the published source fields joined by the unit separator (AD-26)."""
    return hashlib.sha256(_FIELD_SEPARATOR.join(fields).encode("utf-8")).hexdigest()


def _text(value: str, column: str) -> str:
    return value


def _int32(value: str, column: str) -> int:
    return to_int32(value, column=column)


def _required_money(value: str, column: str) -> int | None:
    return to_cents(value, optional=False, column=column)


def _optional_money(value: str, column: str) -> int | None:
    return to_cents(value, optional=True, column=column)


def _date(value: str, column: str) -> str | None:
    return to_date(value, column=column)


Converter = Callable[[str, str], object]

# Expense field -> (source column, converter), in contract order after the three derived fields.
SOURCE_FIELDS: tuple[tuple[str, str, Converter], ...] = (
    ("deputy_name", "txNomeParlamentar", _text),
    ("deputy_registration_id", "ideCadastro", _text),
    ("parliamentary_card_number", "nuCarteiraParlamentar", _text),
    ("legislature_year", "nuLegislatura", _int32),
    ("state", "sgUF", _text),
    ("party", "sgPartido", _text),
    ("legislature_code", "codLegislatura", _int32),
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


def parse_expenses(data: bytes, raw_key: str) -> ParsedExpenses:
    """Parse one CEAP CSV into `Expense` columns, dropping `cpf` and `txtPassageiro` (AD-27)."""
    reader = csv.reader(io.StringIO(_decode(data), newline=""), delimiter=";", quotechar='"', strict=True)
    try:
        header = next(reader)
    except StopIteration as error:
        raise SchemaMismatch("CEAP file is empty") from error
    except csv.Error as error:
        raise SchemaMismatch("CSV syntax error in the header") from error
    _check_header(header)
    # cpf and txtPassageiro stay out: hashed next to 30 published fields, they could be found by brute force.
    hashed = [position for position, column in enumerate(EXPECTED_HEADER) if column not in PERSONAL_DATA_COLUMNS]
    index = {column: position for position, column in enumerate(EXPECTED_HEADER)}
    plan = [(name, index[column], column, convert) for name, column, convert in SOURCE_FIELDS]
    columns: dict[str, list[object]] = {name: [] for name in EXPENSE_FIELDS}
    seen: Counter[str] = Counter()
    line = 0
    try:
        for line, row in enumerate(reader, start=1):
            if len(row) != len(EXPECTED_HEADER):
                raise SchemaMismatch(f"line {line} has {len(row)} fields, expected 32", line=line)
            digest = record_digest([row[position] for position in hashed])
            columns["record_key"].append(f"ceap:{digest}:{seen[digest]}")
            seen[digest] += 1
            columns["raw_key"].append(raw_key)
            columns["source_line"].append(line)
            for name, position, column, convert in plan:
                try:
                    columns[name].append(convert(row[position], column))
                except SchemaMismatch as error:
                    error.line = line
                    raise
    except csv.Error as error:
        raise SchemaMismatch(f"CSV syntax error after line {line}", line=line + 1) from error
    return ParsedExpenses(columns=columns, row_count=line)
