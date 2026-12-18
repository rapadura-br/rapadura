"""Reference unit test for E01 stories: shared fixtures, Given/When/Then, no I/O outside the test's storage root."""

import os
from collections.abc import Callable
from datetime import datetime

import pytest

pytestmark = pytest.mark.unit


def test_run_id_inputs_are_deterministic(fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]) -> None:
    # Given the injectable clock and hex source the package protocol must accept (B-1)
    # When a run id is formatted the way AD-15 describes
    run_id = f"{fixed_clock():%Y%m%dT%H%M%SZ}-{hex_source(4)}"

    # Then its shape is predictable enough to assert on folders and manifests
    assert run_id.startswith("20261218T030000Z-")
    assert len(run_id) == len("20261218T030000Z-a1b2")


def test_each_test_writes_under_its_own_storage_root(storage_uri: str) -> None:
    assert os.environ["RAPADURA_STORAGE_URI"] == storage_uri
