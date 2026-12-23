"""Failure events keep their run context and never echo configuration or row values."""

import json
from collections.abc import Callable
from datetime import datetime

import pytest

from rapadura_intelligence.job import main


@pytest.mark.unit
@pytest.mark.p3
def test_failure_events(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    fixed_clock: Callable[[], datetime],
    hex_source: Callable[[int], str],
) -> None:
    monkeypatch.setenv("RAPADURA_STORAGE_URI", "invalid://private-value")
    assert main(clock=fixed_clock, hex_source=hex_source) == 1
    output = capsys.readouterr()
    assert not output.err
    assert "private-value" not in output.out
    start, end = map(json.loads, output.out.splitlines())
    assert start["run_id"] == end["run_id"]
    assert start["event"] == "run_started"
    assert end["event"] == "run_failed"
    assert end["service"] == "intelligence"
    assert end["level"] == "error"
    assert end["ts"] == "2026-12-18T03:00:00Z"
    assert end["duration_ms"] >= 0
