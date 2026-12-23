"""A transient download failure is tried again before the run gives up (E04 canary, 2026-12-23)."""

import pytest

from rapadura_ingestion.fetch import DownloadError, with_retries

pytestmark = [pytest.mark.unit, pytest.mark.p1]

URL = "http://source.test/Ano-2026.csv.zip"


class _Source:
    """Answers each call with the next outcome: bytes, or an error to raise."""

    def __init__(self, *outcomes: bytes | DownloadError) -> None:
        self.outcomes = list(outcomes)
        self.calls = 0

    def __call__(self, url: str) -> bytes:
        assert url == URL
        self.calls += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, DownloadError):
            raise outcome
        return outcome


def _transient(status: int | None = None) -> DownloadError:
    return DownloadError("timed out", status=status, transient=True)


def _run(
    source: _Source, delays: tuple[float, ...] = (10.0, 60.0)
) -> tuple[bytes, list[float], list[tuple[int, float]]]:
    waits: list[float] = []
    retries: list[tuple[int, float]] = []
    fetch = with_retries(
        source,
        delays=delays,
        on_retry=lambda url, attempt, delay, error: retries.append((attempt, delay)),
        sleep=waits.append,
    )
    return fetch(URL), waits, retries


def test_a_failure_that_passes_is_tried_again_after_each_delay() -> None:
    source = _Source(_transient(), _transient(503), b"zip")

    data, waits, retries = _run(source)

    assert data == b"zip"
    assert source.calls == 3
    assert waits == [10.0, 60.0]
    assert retries == [(1, 10.0), (2, 60.0)]


def test_the_last_error_goes_up_when_every_attempt_fails() -> None:
    last = _transient(502)
    source = _Source(_transient(), _transient(), last)

    with pytest.raises(DownloadError) as raised:
        _run(source)

    assert raised.value is last
    assert source.calls == 3


@pytest.mark.parametrize("status", [404, 403])
def test_a_final_answer_is_not_tried_again(status: int) -> None:
    final = DownloadError(f"answered HTTP {status}", status=status)
    source = _Source(final)
    waits: list[float] = []

    with pytest.raises(DownloadError) as raised:
        with_retries(source, delays=(10.0, 60.0), on_retry=lambda *_: None, sleep=waits.append)(URL)

    assert raised.value is final
    assert (source.calls, waits) == (1, [])


def test_no_delays_means_a_single_attempt() -> None:
    source = _Source(_transient())
    with pytest.raises(DownloadError):
        _run(source, delays=())
    assert source.calls == 1
