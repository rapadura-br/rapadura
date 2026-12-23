"""Thin HTTP edge: download a CEAP zip and extract its single CSV (AD-25)."""

from __future__ import annotations

import http.client
import io
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from collections.abc import Callable, Sequence
from urllib.parse import urlparse

from rapadura_ingestion.sources.ceap import SchemaMismatch

DOWNLOAD_TIMEOUT_S = 300.0
# Waits before the second and the third attempt: a one-off timeout from the Câmara must not alert (E04 canary).
RETRY_DELAYS_S = (10.0, 60.0)

OnRetry = Callable[[str, int, float, "DownloadError"], None]


class DownloadError(RuntimeError):
    """Network failure or HTTP status other than 200. The job logs `download_failed`.

    `transient` marks what may pass on its own (network, 429, 5xx); a 404 or a refused URL is final.
    """

    def __init__(self, message: str, *, status: int | None = None, transient: bool = False) -> None:
        super().__init__(message)
        self.status = status
        self.transient = transient
        self.year: int | None = None  # set by the job, which knows the file


def _transient_status(status: int) -> bool:
    return status == 429 or status >= 500


def fetch_url(url: str, timeout: float = DOWNLOAD_TIMEOUT_S) -> bytes:
    if urlparse(url).scheme not in {"http", "https"}:
        raise DownloadError(f"refusing to fetch a non-HTTP URL: {url}")
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310 - scheme checked above
            if response.status != 200:
                status = response.status
                raise DownloadError(f"{url} answered HTTP {status}", status=status, transient=_transient_status(status))
            data: bytes = response.read()
    except urllib.error.HTTPError as error:
        transient = _transient_status(error.code)
        raise DownloadError(f"{url} answered HTTP {error.code}", status=error.code, transient=transient) from error
    except (OSError, http.client.HTTPException) as error:  # URLError, timeouts, cut connections
        raise DownloadError(f"{url} failed: {error}", transient=True) from error
    return data


def with_retries(
    fetch: Callable[[str], bytes],
    *,
    delays: Sequence[float],
    on_retry: OnRetry,
    sleep: Callable[[float], None] = time.sleep,
) -> Callable[[str], bytes]:
    """Try again after each delay while the failure is transient; the last error goes up unchanged."""

    def fetch_with_retries(url: str) -> bytes:
        for attempt, delay in enumerate(delays, start=1):
            try:
                return fetch(url)
            except DownloadError as error:
                if not error.transient:
                    raise
                on_retry(url, attempt, delay, error)
                sleep(delay)
        return fetch(url)

    return fetch_with_retries


def extract_csv(archive: bytes) -> bytes:
    """Return the bytes of the only CSV in the zip; anything else is a format change."""
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            members = [info for info in bundle.infolist() if not info.is_dir()]
            if len(members) != 1 or not members[0].filename.lower().endswith(".csv"):
                names = [info.filename for info in members]
                raise SchemaMismatch(f"zip must hold exactly one CSV, found {names}")
            return bundle.read(members[0])
    except (zipfile.BadZipFile, zlib.error, NotImplementedError, RuntimeError) as error:
        # Not a zip, corrupt data, unknown compression, or an encrypted member.
        raise SchemaMismatch(f"download is not a readable zip file: {error}") from error
