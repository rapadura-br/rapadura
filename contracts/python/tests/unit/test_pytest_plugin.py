"""The shared fixtures keep tests deterministic and isolated (B-1, storage isolation)."""

import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit


def test_fixed_clock_is_utc_and_frozen(fixed_clock: Callable[[], datetime]) -> None:
    first = fixed_clock()
    assert first == datetime(2026, 12, 18, 3, 0, 0, tzinfo=UTC)
    assert first.tzinfo is UTC


def test_hex_source_yields_lowercase_hex_of_requested_size(hex_source: Callable[[int], str]) -> None:
    value = hex_source(4)
    assert len(value) == 4
    assert set(value) <= set("0123456789abcdef")


def test_storage_uri_is_a_private_file_root_per_test(storage_uri: str, tmp_path: Path) -> None:
    assert os.environ["RAPADURA_STORAGE_URI"] == storage_uri
    assert storage_uri.startswith("file://")
    assert Path(storage_uri.removeprefix("file://")).is_relative_to(tmp_path)


def test_shared_fixture_directories_exist(ceap_fixture_dir: Path, sample_packages_dir: Path) -> None:
    assert ceap_fixture_dir.is_dir()
    assert sample_packages_dir.is_dir()


def test_fake_is_seeded_per_test(fake) -> None:
    assert fake.locales == ["pt_BR"]
    assert fake.name()
