"""Opaque keys for people (LS-REQ-07): packages match people by these and never carry a document.

A plain hash would not do: whoever has the public source could hash every name and CPF fragment in it. The secret stays
in the environment of the ingestion (INV-7). Changing `NAME_RULES` or the secret changes `key_id`, and the packages that
hold keys must then be written again.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import unicodedata
from collections.abc import Iterable

NAME_RULES = "v1"

_SEPARATOR = "\x1f"
_NOT_A_LETTER = re.compile(r"[^A-Z]+")
_APOSTROPHES = re.compile(r"['`\u00b4\u2018\u2019]")
_VISIBLE_DIGITS = re.compile(r"[0-9]{6}")
# Sole proprietors carry the company size after the name.
_SIZE_SUFFIXES = frozenset({"ME", "MEI", "EPP"})


def normalize_name(name: str) -> str:
    """Upper case ASCII letters and single spaces: `60.632.330 José d'Ávila` -> `JOSE DAVILA`."""
    decomposed = unicodedata.normalize("NFKD", _APOSTROPHES.sub("", name))
    letters = "".join(char for char in decomposed if not unicodedata.combining(char))
    return _NOT_A_LETTER.sub(" ", letters.upper()).strip()


def normalize_supplier_name(name: str) -> str:
    """`normalize_name` without the company size at the end."""
    words = normalize_name(name).split(" ")
    while len(words) > 1 and words[-1] in _SIZE_SUFFIXES:
        words.pop()
    return " ".join(words)


class PersonKeys:
    """Makes the keys of one secret."""

    def __init__(self, secret: str) -> None:
        self._secret = secret.encode("utf-8")
        self.key_id = self._digest("key_id", NAME_RULES)[:16]

    def _digest(self, *parts: str) -> str:
        return hmac.new(self._secret, _SEPARATOR.join(parts).encode("utf-8"), hashlib.sha256).hexdigest()

    def name_key(self, normalized_name: str) -> str:
        return self._digest("name", normalized_name)

    def person_key(self, normalized_name: str, visible_digits: str) -> str:
        """`visible_digits` are the 4th to the 9th digits of the CPF, the ones the Receita publishes."""
        if not _VISIBLE_DIGITS.fullmatch(visible_digits):
            raise ValueError("a person key needs the six visible CPF digits")
        return self._digest("person", normalized_name, visible_digits)

    def digest_of(self, values: Iterable[str]) -> str:
        """One digest for a set of values, whatever their order."""
        return self._digest("set", *sorted(values))
