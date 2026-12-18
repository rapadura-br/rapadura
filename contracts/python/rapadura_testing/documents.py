"""Brazilian supplier-document factories (CPF/CNPJ) for the R-019 case table (P0-009).

Pure functions over an injected `random.Random`, so every case is reproducible from the test's seed.
The check-digit algorithm lives here only to *generate* data; tests that judge a rule must assert
against the case's declared expectation, never recompute it with this module.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import StrEnum

_CPF_WEIGHTS_1 = tuple(range(10, 1, -1))
_CPF_WEIGHTS_2 = tuple(range(11, 1, -1))
_CNPJ_WEIGHTS_1 = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
_CNPJ_WEIGHTS_2 = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)


def _check_digit(digits: list[int], weights: tuple[int, ...]) -> int:
    remainder = sum(d * w for d, w in zip(digits, weights, strict=True)) % 11
    return 0 if remainder < 2 else 11 - remainder


def _non_repeated_base(rng: random.Random, size: int) -> list[int]:
    while True:
        base = [rng.randrange(10) for _ in range(size)]
        if len(set(base)) > 1:
            return base


def _with_wrong_last_digit(valid: str) -> str:
    last = int(valid[-1])
    return valid[:-1] + str((last + 1) % 10)


def cpf(rng: random.Random, *, valid: bool = True, formatted: bool = False) -> str:
    """Return an 11-digit CPF; `valid=False` breaks only the last check digit."""
    base = _non_repeated_base(rng, 9)
    first = _check_digit(base, _CPF_WEIGHTS_1)
    second = _check_digit([*base, first], _CPF_WEIGHTS_2)
    number = "".join(map(str, [*base, first, second]))
    if not valid:
        number = _with_wrong_last_digit(number)
    if formatted:
        return f"{number[:3]}.{number[3:6]}.{number[6:9]}-{number[9:]}"
    return number


def cnpj(rng: random.Random, *, valid: bool = True, formatted: bool = False) -> str:
    """Return a 14-digit CNPJ; `valid=False` breaks only the last check digit."""
    base = [*_non_repeated_base(rng, 8), 0, 0, 0, 1]
    first = _check_digit(base, _CNPJ_WEIGHTS_1)
    second = _check_digit([*base, first], _CNPJ_WEIGHTS_2)
    number = "".join(map(str, [*base, first, second]))
    if not valid:
        number = _with_wrong_last_digit(number)
    if formatted:
        return f"{number[:2]}.{number[2:5]}.{number[5:8]}/{number[8:12]}-{number[12:]}"
    return number


class Expectation(StrEnum):
    """What `ceap_invalid_supplier_document` must output for a supplier document."""

    CANDIDATE = "candidate"  # wrong check digit -> one candidate Indício
    NO_CANDIDATE = "no_candidate"  # valid, empty or masked -> nothing (author decision 2026-12-18)
    UNDECIDED = "undecided"  # listed by the test design, outcome decided in E02 refinement


@dataclass(frozen=True, slots=True)
class SupplierDocumentCase:
    case_id: str
    document: str
    expectation: Expectation


def supplier_document_cases(rng: random.Random) -> list[SupplierDocumentCase]:
    """The R-019 case table: every class the test design lists, with its expected rule outcome."""
    no, yes, tbd = Expectation.NO_CANDIDATE, Expectation.CANDIDATE, Expectation.UNDECIDED
    return [
        SupplierDocumentCase("cnpj-valid-digits", cnpj(rng), no),
        SupplierDocumentCase("cnpj-valid-formatted", cnpj(rng, formatted=True), no),
        SupplierDocumentCase("cnpj-wrong-check-digit", cnpj(rng, valid=False), yes),
        SupplierDocumentCase("cnpj-wrong-check-digit-formatted", cnpj(rng, valid=False, formatted=True), yes),
        SupplierDocumentCase("cpf-valid-digits", cpf(rng), no),
        SupplierDocumentCase("cpf-valid-formatted", cpf(rng, formatted=True), no),
        SupplierDocumentCase("cpf-wrong-check-digit", cpf(rng, valid=False), yes),
        SupplierDocumentCase("cpf-wrong-check-digit-formatted", cpf(rng, valid=False, formatted=True), yes),
        SupplierDocumentCase("empty", "", no),
        SupplierDocumentCase("whitespace", "   ", no),
        SupplierDocumentCase("masked-cpf", "***.456.789-**", no),
        SupplierDocumentCase("all-zeros-cnpj", "00000000000000", tbd),
        SupplierDocumentCase("wrong-length", "1234567890", tbd),
    ]
