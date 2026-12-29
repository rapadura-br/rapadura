"""Employees file of the Câmara open data. Pure functional core, no I/O.

Format measured on 2026-12: UTF-8 with BOM, `;` separator, quoted fields, header, about 15 thousand rows, written again
every night. It lists who works in the Câmara on that day. Errors name the line and the column, never the value: every
line is about a person (LS-REQ-16).
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date

from rapadura_ingestion.person_keys import PersonKeys, normalize_name
from rapadura_ingestion.sources.ceap import SchemaMismatch

STAFF_MESSAGE = "rapadura.office_staff.v1.StaffMember"
SOURCE_FILE_MESSAGE = "rapadura.office_staff.v1.SourceFile"

_COLUMNS = frozenset({"codGrupo", "nome", "dataNomeacao", "dataInicioHistorico", "uriLotacao"})
# The deputies are in the file too, each one in their own office.
_DEPUTY_GROUP = "5"
_DEPUTY_OFFICE = re.compile(r"https?://dadosabertos\.camara\.leg\.br/api/v[0-9]+/deputados/([0-9]+)")
_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


@dataclass(frozen=True, slots=True)
class ParsedStaff:
    rows: list[dict[str, object]]
    row_count: int


def _date(value: str, column: str) -> str | None:
    if not value:
        return None
    try:
        if not _ISO_DATE.fullmatch(value):
            raise ValueError
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise SchemaMismatch("invalid date", column=column) from None


def _member(fields: dict[str, str], keys: PersonKeys) -> dict[str, object] | None:
    """The row of a person in the office of a deputy; None for any other employee."""
    if "/deputados/" not in fields["uriLotacao"]:
        return None
    office = _DEPUTY_OFFICE.fullmatch(fields["uriLotacao"])
    if not office:
        raise SchemaMismatch("unexpected office address", column="uriLotacao")
    if not fields["codGrupo"]:
        raise SchemaMismatch("empty group", column="codGrupo")
    if fields["codGrupo"] == _DEPUTY_GROUP:
        return None
    name = normalize_name(fields["nome"])
    if not name:
        raise SchemaMismatch("empty name", column="nome")
    return {
        "deputy_registration_id": office[1],
        "staff_name": fields["nome"],
        "name_key": keys.name_key(name),
        "appointed_on": _date(fields["dataNomeacao"], "dataNomeacao"),
        "history_start_on": _date(fields["dataInicioHistorico"], "dataInicioHistorico"),
    }


def parse_staff(content: bytes, keys: PersonKeys) -> ParsedStaff:
    """Keep only the people in the office of a deputy. A file with none is a changed format (LS-REQ-20)."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise SchemaMismatch("the employees file is not UTF-8") from None
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=";", strict=True)
    rows: list[dict[str, object]] = []
    count = 0
    try:
        header = next(reader, [])
        if len(set(header)) != len(header) or not set(header) >= _COLUMNS:
            raise SchemaMismatch("the employees file does not have the expected columns")
        for fields in reader:
            count += 1
            if len(fields) != len(header):
                raise SchemaMismatch(f"expected {len(header)} columns, found {len(fields)}")
            member = _member(dict(zip(header, fields, strict=True)), keys)
            if member:
                rows.append({**member, "source_line": reader.line_num})
    except SchemaMismatch as error:
        raise SchemaMismatch(str(error), column=error.column, line=reader.line_num) from None
    except csv.Error:
        # The message of csv.Error may quote the data.
        raise SchemaMismatch("malformed CSV", line=reader.line_num) from None
    if not rows:
        raise SchemaMismatch("the employees file has nobody in the office of a deputy")
    return ParsedStaff(rows, count)


def _period(row: dict[str, object]) -> tuple[object, ...]:
    return tuple(row[name] for name in ("deputy_registration_id", "staff_name", "appointed_on", "history_start_on"))


def merge_history(
    previous: list[dict[str, object]], parsed: ParsedStaff, *, file_date: str, sha256: str, keys: PersonKeys
) -> list[dict[str, object]]:
    """The rows of the last package with the ones of a newer file: who left stays with the last date they were seen."""
    merged = {
        _period(row): {**row, "name_key": keys.name_key(normalize_name(str(row["staff_name"])))} for row in previous
    }
    for row in parsed.rows:
        known = merged.get(_period(row))
        merged[_period(row)] = {
            **row,
            "first_seen_on": known["first_seen_on"] if known else file_date,
            "last_seen_on": file_date,
            "source_sha256": sha256,
        }
    return sorted(merged.values(), key=lambda row: tuple(str(value) for value in _period(row)))
