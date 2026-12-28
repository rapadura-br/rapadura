"""Keys that stand for people in the packages (LS-REQ-07)."""

import pytest

from rapadura_ingestion.person_keys import PersonKeys, normalize_name, normalize_supplier_name

pytestmark = [pytest.mark.unit, pytest.mark.p0]

SECRET = "test-only-" * 4


@pytest.mark.parametrize(
    ("written", "normalized"),
    [
        ("José  da Conceição", "JOSE DA CONCEICAO"),
        ("maria d'ávila", "MARIA DAVILA"),
        ("60.632.330 Ana Souza", "ANA SOUZA"),
        ("Ana Souza 00000000000", "ANA SOUZA"),
        ("123", ""),
    ],
)
def test_the_same_person_has_one_normalized_name(written: str, normalized: str) -> None:
    assert normalize_name(written) == normalized


@pytest.mark.parametrize(
    ("written", "normalized"), [("Ana Souza - ME", "ANA SOUZA"), ("ANA SOUZA MEI EPP", "ANA SOUZA"), ("ME", "ME")]
)
def test_the_company_size_is_not_part_of_the_name(written: str, normalized: str) -> None:
    assert normalize_supplier_name(written) == normalized


def test_keys_depend_on_the_secret_the_use_and_the_value() -> None:
    keys, other = PersonKeys(SECRET), PersonKeys(SECRET[::-1])
    made = [
        keys.name_key("ANA SOUZA"),
        other.name_key("ANA SOUZA"),
        keys.name_key("ANA SOUSA"),
        keys.person_key("ANA SOUZA", "000111"),
        keys.person_key("ANA SOUZA", "000112"),
        keys.digest_of(["ANA SOUZA"]),
    ]
    assert len(set(made)) == len(made)
    assert keys.name_key("ANA SOUZA") == PersonKeys(SECRET).name_key("ANA SOUZA")
    assert keys.key_id != other.key_id


def test_a_set_has_one_digest_in_any_order() -> None:
    keys = PersonKeys(SECRET)
    assert keys.digest_of(["a", "b"]) == keys.digest_of(["b", "a"]) != keys.digest_of(["ab"])


def test_a_person_key_needs_the_six_digits() -> None:
    with pytest.raises(ValueError, match="six visible"):
        PersonKeys(SECRET).person_key("ANA SOUZA", "")
