"""E01-REQ-06 / B-1: the run id is the injected UTC start time plus 4 hex characters (AD-15)."""

import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone

import pytest

from rapadura_contracts.package import new_run_id, utc_timestamp

pytestmark = [pytest.mark.unit, pytest.mark.p0]


def test_run_id_is_the_clock_time_plus_four_hex(
    fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]
) -> None:
    # Given the frozen clock and the seeded hex source
    # When a run id is created
    run_id = new_run_id(fixed_clock, hex_source)

    # Then it is the UTC start time plus 4 lowercase hex characters
    assert re.fullmatch(r"20261218T030000Z-[0-9a-f]{4}", run_id)


def test_run_id_converts_a_local_clock_to_utc() -> None:
    brasilia = timezone(timedelta(hours=-3))
    run_id = new_run_id(lambda: datetime(2026, 12, 18, 0, 0, 0, tzinfo=brasilia), lambda _size: "a1b2")
    assert run_id == "20261218T030000Z-a1b2"


@pytest.mark.parametrize("suffix", ["A1B2", "a1b", "a1b2c", "zzzz"])
def test_run_id_rejects_a_suffix_that_is_not_four_lowercase_hex(suffix: str) -> None:
    with pytest.raises(ValueError, match="4 lowercase hex"):
        new_run_id(lambda: datetime(2026, 12, 18, tzinfo=UTC), lambda _size: suffix)


def test_run_id_rejects_a_naive_clock() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        new_run_id(lambda: datetime(2026, 12, 18), lambda _size: "a1b2")


def test_utc_timestamp_uses_z_and_second_precision() -> None:
    moment = datetime(2026, 12, 18, 3, 4, 5, 678000, tzinfo=timezone(timedelta(hours=-3)))
    assert utc_timestamp(moment) == "2026-12-18T06:04:05Z"
    with pytest.raises(ValueError, match="timezone-aware"):
        utc_timestamp(datetime(2026, 12, 18))
