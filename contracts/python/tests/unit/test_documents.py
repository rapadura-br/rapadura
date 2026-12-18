"""The R-019 document factories generate what they claim (checked against an independent oracle)."""

import random
import re

import pytest

from rapadura_testing.documents import Expectation, cnpj, cpf, supplier_document_cases

pytestmark = pytest.mark.unit


def _oracle_is_valid(document: str) -> bool:
    """Independent check-digit oracle, written from the Receita Federal definition, test-only."""
    digits = [int(c) for c in re.sub(r"\D", "", document)]
    if len(digits) == 11:
        weight_sets = [list(range(10, 1, -1)), list(range(11, 1, -1))]
    elif len(digits) == 14:
        weight_sets = [[5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]]
    else:
        return False
    for position, weights in zip((-2, -1), weight_sets, strict=True):
        body = digits[: len(weights)]
        remainder = sum(d * w for d, w in zip(body, weights, strict=True)) % 11
        expected = 0 if remainder < 2 else 11 - remainder
        if digits[position] != expected:
            return False
    return True


@pytest.mark.parametrize(
    ("document", "valid"),
    [
        ("529.982.247-25", True),  # widely published valid CPF example
        ("529.982.247-26", False),
        ("11.444.777/0001-61", True),  # widely published valid CNPJ example
        ("11.444.777/0001-62", False),
    ],
)
def test_oracle_agrees_with_published_examples(document: str, valid: bool) -> None:
    assert _oracle_is_valid(document) is valid


@pytest.mark.parametrize("formatted", [False, True])
@pytest.mark.parametrize("valid", [True, False])
@pytest.mark.parametrize("factory", [cpf, cnpj], ids=["cpf", "cnpj"])
def test_factory_output_matches_requested_validity(rng: random.Random, factory, valid: bool, formatted: bool) -> None:
    # Given a seeded rng / When 50 documents are generated / Then the oracle agrees with every one
    for _ in range(50):
        document = factory(rng, valid=valid, formatted=formatted)
        assert _oracle_is_valid(document) is valid, document
        assert bool(re.search(r"\D", document)) is formatted


def test_factories_are_reproducible_from_the_seed() -> None:
    # Golden values pinned on 2026-12-18: a change here means every seeded case table changed too.
    assert cpf(random.Random(7)) == "52601815906"
    assert cnpj(random.Random(7)) == "52601815000120"
    assert cpf(random.Random(7), valid=False, formatted=True) == "526.018.159-07"


def test_case_table_covers_every_class_from_the_test_design(rng: random.Random) -> None:
    cases = supplier_document_cases(rng)
    ids = [case.case_id for case in cases]
    assert len(ids) == len(set(ids))
    for required in ("valid", "wrong-check-digit", "formatted", "empty", "masked", "all-zeros", "wrong-length"):
        assert any(required in case_id for case_id in ids), required


def test_case_table_expectations_follow_validity(rng: random.Random) -> None:
    for case in supplier_document_cases(rng):
        if case.expectation is Expectation.CANDIDATE:
            assert not _oracle_is_valid(case.document), case
        if case.expectation is Expectation.NO_CANDIDATE and case.document.strip() and "*" not in case.document:
            assert _oracle_is_valid(case.document), case
