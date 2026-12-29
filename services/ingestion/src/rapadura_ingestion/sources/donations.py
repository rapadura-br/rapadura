"""Campaign donations published by the TSE, and the civil names that lead to them. Pure functional core, no I/O.

Formats measured on 2026-12. Deputies: CSV of the Câmara open data, UTF-8 with BOM. Donations: one CSV per election with
the income of every candidate, cp1252. Both have a header, `;` separator and quoted fields. Errors name the line and the
column, never the value: every line is about a person (LS-REQ-16).
"""

from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from typing import IO

from rapadura_ingestion.person_keys import PersonKeys, normalize_name
from rapadura_ingestion.sources.ceap import SchemaMismatch

DONATION_MESSAGE = "rapadura.campaign_donations.v1.Donation"
SOURCE_FILE_MESSAGE = "rapadura.campaign_donations.v1.SourceFile"

_DEPUTY_COLUMNS = frozenset({"uri", "nomeCivil"})
_DEPUTY_URI = re.compile(r"https?://dadosabertos\.camara\.leg\.br/api/v[0-9]+/deputados/([0-9]+)")
_DONATION_COLUMNS = frozenset(
    {
        "AA_ELEICAO",
        "SG_UF",
        "DS_CARGO",
        "SQ_CANDIDATO",
        "NM_CANDIDATO",
        "NR_CPF_CANDIDATO",
        "DS_ORIGEM_RECEITA",
        "DS_NATUREZA_RECEITA",
        "NR_CPF_CNPJ_DOADOR",
        "NM_DOADOR",
        "NM_DOADOR_RFB",
        "SQ_RECEITA",
        "DT_RECEITA",
        "VR_RECEITA",
    }
)
_FROM_PEOPLE = "RECURSOS DE PESSOAS FISICAS"
_IN_MONEY, _IN_KIND = "FINANCEIRO", "ESTIMAVEL"
# The TSE writes #NULO# or #NE# where it has no value.
_NULL = "#"
_CPF = re.compile(r"[0-9]{11}")
_ID = re.compile(r"[0-9]+")
_VALUE = re.compile(r"([0-9]+)(?:,([0-9]{1,2}))?")

# The same few thousand candidates and labels repeat over the whole file.
_normalize = lru_cache(maxsize=1 << 16)(normalize_name)

# A civil name and a state: the TSE publishes neither the id of the deputy nor, since 2026, the CPF of the candidate.
Person = tuple[str, str]


@dataclass(frozen=True, slots=True)
class ParsedDonations:
    rows: list[dict[str, object]]
    row_count: int
    # Deputies with a candidate in the file, and the ones left out because more than one candidate could be them.
    matched: frozenset[str]
    ambiguous: frozenset[str]


def _rows(stream: IO[bytes], encoding: str, columns: frozenset[str], what: str) -> Iterator[tuple[int, dict[str, str]]]:
    """Physical line and fields of each row. Errors raised while a row is in use get its line."""
    # The TSE leaves a few bytes that cp1252 does not have.
    text = io.TextIOWrapper(stream, encoding=encoding, errors="replace", newline="")
    reader = csv.reader(text, delimiter=";", strict=True)
    try:
        header = next(reader, [])
        if len(set(header)) != len(header) or not set(header) >= columns:
            raise SchemaMismatch(f"{what} does not have the expected columns")
        for fields in reader:
            if len(fields) != len(header):
                raise SchemaMismatch(
                    f"{what}: expected {len(header)} columns, found {len(fields)}", line=reader.line_num
                )
            yield reader.line_num, dict(zip(header, fields, strict=True))
    except csv.Error:
        # The message of csv.Error may quote the data.
        raise SchemaMismatch(f"{what}: malformed CSV", line=reader.line_num) from None


def parse_civil_names(stream: IO[bytes]) -> tuple[dict[str, str], int]:
    """Normalized civil name by deputy id, and the rows read."""
    names: dict[str, str] = {}
    count = 0
    for line, fields in _rows(stream, "utf-8-sig", _DEPUTY_COLUMNS, "the list of deputies"):
        count += 1
        deputy = _DEPUTY_URI.fullmatch(fields["uri"])
        if not deputy:
            raise SchemaMismatch("unexpected deputy address", column="uri", line=line)
        if name := normalize_name(fields["nomeCivil"]):
            names[deputy[1]] = name
    return names, count


def _cents(value: str, line: int) -> int:
    parts = _VALUE.fullmatch(value)
    if not parts:
        raise SchemaMismatch("invalid value", column="VR_RECEITA", line=line)
    return int(parts[1]) * 100 + int((parts[2] or "").ljust(2, "0"))


def _iso_date(value: str, line: int) -> str:
    try:
        return datetime.strptime(value, "%d/%m/%Y").date().isoformat()
    except ValueError:
        raise SchemaMismatch("invalid date", column="DT_RECEITA", line=line) from None


def _from_a_person_in_money(fields: dict[str, str], line: int) -> bool:
    if _normalize(fields["DS_ORIGEM_RECEITA"]) != _FROM_PEOPLE:
        return False
    kind = _normalize(fields["DS_NATUREZA_RECEITA"])
    if kind not in {_IN_MONEY, _IN_KIND}:
        raise SchemaMismatch("unknown kind of donation", column="DS_NATUREZA_RECEITA", line=line)
    # A handful of rows give a company or no document as the person.
    return kind == _IN_MONEY and _CPF.fullmatch(fields["NR_CPF_CNPJ_DOADOR"]) is not None


def _donation(fields: dict[str, str], line: int, year: int, keys: PersonKeys) -> dict[str, object]:
    column = "NM_DOADOR" if fields["NM_DOADOR_RFB"].startswith(_NULL) else "NM_DOADOR_RFB"
    name = normalize_name(fields[column])
    if not name or fields[column].startswith(_NULL):
        raise SchemaMismatch("empty name", column=column, line=line)
    if not _ID.fullmatch(fields["SQ_RECEITA"]):
        raise SchemaMismatch("invalid receipt id", column="SQ_RECEITA", line=line)
    return {
        "election_year": year,
        "state": fields["SG_UF"],
        "office": fields["DS_CARGO"],
        "candidate_id": fields["SQ_CANDIDATO"],
        "receipt_id": fields["SQ_RECEITA"],
        "donor_name": fields[column],
        "name_key": keys.name_key(name),
        "person_key": keys.person_key(name, fields["NR_CPF_CNPJ_DOADOR"][3:9]),
        "value_cents": _cents(fields["VR_RECEITA"], line),
        "donated_on": _iso_date(fields["DT_RECEITA"], line),
        "source_line": line,
    }


def _one_person(candidates: Iterable[tuple[str, str]]) -> bool:
    """One candidate id, or several with the same CPF: someone who changed office during the campaign."""
    ids, documents = (set(values) for values in zip(*candidates, strict=True))
    return len(ids) == 1 or (len(documents) == 1 and all(_CPF.fullmatch(document) for document in documents))


def parse_donations(
    stream: IO[bytes], year: int, deputies: dict[Person, set[str]], keys: PersonKeys
) -> ParsedDonations:
    """Read the file line by line and keep the donations to the deputies (LS-REQ-21, LS-REQ-22)."""
    candidates: dict[Person, set[tuple[str, str]]] = defaultdict(set)
    donations: dict[Person, list[dict[str, object]]] = defaultdict(list)
    count = 0
    people_seen = False
    for line, fields in _rows(stream, "cp1252", _DONATION_COLUMNS, f"the donations of {year}"):
        count += 1
        if fields["AA_ELEICAO"] != str(year):
            raise SchemaMismatch("another election in the file", column="AA_ELEICAO", line=line)
        in_money = _from_a_person_in_money(fields, line)
        people_seen = people_seen or in_money
        person = (_normalize(fields["NM_CANDIDATO"]), fields["SG_UF"])
        if person not in deputies:
            continue
        if not _ID.fullmatch(fields["SQ_CANDIDATO"]):
            raise SchemaMismatch("invalid candidate id", column="SQ_CANDIDATO", line=line)
        candidates[person].add((fields["SQ_CANDIDATO"], fields["NR_CPF_CANDIDATO"]))
        if in_money:
            donations[person].append(_donation(fields, line, year, keys))
    if not people_seen:
        raise SchemaMismatch(f"the donations of {year} have no money from people")

    clear = {person for person, found in candidates.items() if len(deputies[person]) == 1 and _one_person(found)}
    rows = [
        {"deputy_registration_id": deputy, **row}
        for person in sorted(clear)
        for deputy in deputies[person]
        for row in donations[person]
    ]
    if len({row["receipt_id"] for row in rows}) != len(rows):
        raise SchemaMismatch(f"the donations of {year} repeat a receipt", column="SQ_RECEITA")
    return ParsedDonations(
        rows=rows,
        row_count=count,
        matched=frozenset(deputy for person in clear for deputy in deputies[person]),
        ambiguous=frozenset(deputy for person in candidates.keys() - clear for deputy in deputies[person]),
    )
