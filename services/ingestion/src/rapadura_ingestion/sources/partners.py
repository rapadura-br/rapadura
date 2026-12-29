"""Receita partner files: the folder listing and the CSV lines. Pure functional core, no I/O beyond the given stream.

Format measured on 2026-12: one folder per month in a public WebDAV share, `Socios0.zip` to `Socios9.zip`, each with one
CSV: Latin-1, `;` separator, quoted fields, 11 columns, no header. Errors here name the line and the column, never the
value: every line is about a person (LS-REQ-16).
"""

from __future__ import annotations

import csv
import io
import re
import xml.etree.ElementTree as ET
from collections.abc import Collection, Iterator
from dataclasses import dataclass
from datetime import date
from typing import IO

from rapadura_ingestion.person_keys import PersonKeys, normalize_name
from rapadura_ingestion.sources.ceap import SchemaMismatch

PARTNER_MESSAGE = "rapadura.company_partners.v1.Partner"
SUPPLIER_NAME_MESSAGE = "rapadura.company_partners.v1.SupplierName"
SOURCE_FILE_MESSAGE = "rapadura.company_partners.v1.SourceFile"

FILE_NAMES: tuple[str, ...] = tuple(f"Socios{index}.zip" for index in range(10))

_COLUMNS = 11
_PERSON = "2"
_KINDS = frozenset({"1", _PERSON, "3"})
_MONTH = re.compile(r"[0-9]{4}-(?:0[1-9]|1[0-2])")
_ROOT = re.compile(r"[0-9A-Z]{8}")
_MASKED_CPF = re.compile(r"\*{3}([0-9]{6})\*{2}")
_CODE = re.compile(r"[0-9]{1,3}")
_NO_DATE = re.compile(r"0*")
_PARTNER_FILE = re.compile(r"Socios.*\.zip", re.IGNORECASE)
_DAV = "{DAV:}"


@dataclass(frozen=True, slots=True)
class RemoteFile:
    name: str
    size_bytes: int
    # Empty when a person downloaded the file: the browser does not keep it.
    etag: str


def _entries(listing: bytes) -> Iterator[tuple[str, ET.Element]]:
    """Last path segment and properties of each entry. The rest of the address is never used: the job builds its own."""
    try:
        text = listing.decode("utf-8")
        if "<!" in text:  # no DTD, so no entity can expand
            raise SchemaMismatch("the folder listing has a document type")
        root = ET.fromstring(text)  # noqa: S314 - DTDs refused above, size capped by the caller
    except (UnicodeDecodeError, ET.ParseError, ValueError) as error:
        if isinstance(error, SchemaMismatch):
            raise
        raise SchemaMismatch("the folder listing is not readable XML") from error
    for response in root.iter(f"{_DAV}response"):
        yield (response.findtext(f"{_DAV}href") or "").rstrip("/").rsplit("/", 1)[-1], response


def is_month(value: str) -> bool:
    return _MONTH.fullmatch(value) is not None


def check_file_names(names: Collection[str]) -> None:
    """Exactly the ten partner files, or the run stops (LS-REQ-05). Names that are not partner files do not count."""
    difference = sorted({name for name in names if _PARTNER_FILE.fullmatch(name)} ^ set(FILE_NAMES))
    if difference:
        raise SchemaMismatch(f"the month does not have the ten expected partner files: {difference}")


def latest_month(listing: bytes) -> str:
    months = [name for name, _ in _entries(listing) if _MONTH.fullmatch(name)]
    if not months:
        raise SchemaMismatch("the folder listing has no month")
    return max(months)


def partner_files(listing: bytes) -> list[RemoteFile]:
    """The ten partner files of a month, in order. A missing, repeated or extra one stops the run (LS-REQ-05)."""
    found: dict[str, RemoteFile] = {}
    for name, entry in _entries(listing):
        if not _PARTNER_FILE.fullmatch(name):
            continue
        size = entry.findtext(f".//{_DAV}getcontentlength") or ""
        etag = entry.findtext(f".//{_DAV}getetag") or ""
        if name in found or not re.fullmatch(r"[1-9][0-9]{0,11}", size) or not etag:
            raise SchemaMismatch(f"the folder listing repeats {name} or lacks its size or ETag")
        found[name] = RemoteFile(name, int(size), etag)
    check_file_names(found)
    return [found[name] for name in FILE_NAMES]


@dataclass(frozen=True, slots=True)
class ParsedPartners:
    rows: list[dict[str, object]]
    row_count: int
    # Suppliers with any line, of a person or not: the others are the sole proprietors.
    roots_found: frozenset[str]


def _start_date(value: str) -> str | None:
    if _NO_DATE.fullmatch(value):
        return None
    try:
        if not re.fullmatch(r"[0-9]{8}", value):
            raise ValueError
        return date(int(value[:4]), int(value[4:6]), int(value[6:])).isoformat()
    except ValueError:
        raise SchemaMismatch("invalid date", column="start_date") from None


def _partner(fields: list[str], keys: PersonKeys) -> dict[str, object]:
    masked = _MASKED_CPF.fullmatch(fields[3])
    name = normalize_name(fields[2])
    if not masked:
        raise SchemaMismatch("unexpected document mask", column="document")
    if not name:
        raise SchemaMismatch("empty name", column="name")
    if not _CODE.fullmatch(fields[4]):
        raise SchemaMismatch("invalid qualification", column="qualification")
    return {
        "company_root": fields[0],
        "partner_name": fields[2],
        "name_key": keys.name_key(name),
        "person_key": keys.person_key(name, masked[1]),
        "qualification_code": fields[4],
        "start_date": _start_date(fields[5]),
    }


def parse_partners(stream: IO[bytes], file_name: str, roots: Collection[str], keys: PersonKeys) -> ParsedPartners:
    """Read the whole file line by line and keep only the people of the companies in `roots` (LS-REQ-02, LS-REQ-06)."""
    rows: list[dict[str, object]] = []
    found: set[str] = set()
    count = 0
    reader = csv.reader(io.TextIOWrapper(stream, encoding="latin-1", newline=""), delimiter=";", strict=True)
    try:
        for fields in reader:
            count += 1
            if len(fields) != _COLUMNS:
                raise SchemaMismatch(f"expected {_COLUMNS} columns, found {len(fields)}")
            root, kind = fields[0], fields[1]
            if not _ROOT.fullmatch(root):
                raise SchemaMismatch("invalid company root", column="company_root")
            if kind not in _KINDS:
                raise SchemaMismatch("unknown partner kind", column="kind")
            if root not in roots:
                continue
            found.add(root)
            if kind == _PERSON:
                rows.append({**_partner(fields, keys), "source_file": file_name, "source_line": reader.line_num})
    except SchemaMismatch as error:
        raise SchemaMismatch(f"{file_name}: {error}", column=error.column, line=reader.line_num) from None
    except csv.Error:
        # The message of csv.Error may quote the data.
        raise SchemaMismatch(f"{file_name}: malformed CSV", line=reader.line_num) from None
    if not count:
        raise SchemaMismatch(f"{file_name} has no lines")
    return ParsedPartners(rows, count, frozenset(found))
