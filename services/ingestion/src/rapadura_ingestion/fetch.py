"""Thin HTTP edge: download a CEAP zip and extract its single CSV (AD-25); list and download the Receita files;
fetch the dated employees file of the Câmara."""

from __future__ import annotations

import hashlib
import http.client
import io
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from functools import partial
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from rapadura_ingestion.sources.ceap import SchemaMismatch

DOWNLOAD_TIMEOUT_S = 300.0
# Waits before the second and the third attempt: a one-off timeout from the Câmara must not alert (E04 canary).
RETRY_DELAYS_S = (10.0, 60.0)

# A month listing has about 40 entries and 20 kB.
MAX_LISTING_BYTES = 5_000_000
# The employees file has 3.5 MB.
MAX_DATED_BYTES = 50_000_000
_CHUNK_BYTES = 1 << 20
# Part of a remote file per request. The TSE server often stalls: a small part is cheap to ask again.
PART_BYTES = 1 << 21
PART_TIMEOUT_S = 60.0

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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


_NO_REDIRECT = urllib.request.build_opener(_NoRedirect)


@contextmanager
def _open(
    url: str,
    open_url: Callable[..., Any],
    *,
    status: int = 200,
    method: str = "GET",
    timeout: float,
    headers: Mapping[str, str] | None = None,
) -> Iterator[Any]:
    """The response, with every failure of the request or of the reads inside the block as a `DownloadError`."""
    if urlparse(url).scheme not in {"http", "https"}:
        raise DownloadError(f"refusing to fetch a non-HTTP URL: {url}")
    depth = {"Depth": "1"} if method == "PROPFIND" else {}
    request = urllib.request.Request(url, method=method, headers={**depth, **(headers or {})})  # noqa: S310 - scheme checked above
    try:
        with open_url(request, timeout=timeout) as response:
            if response.status != status:
                found = response.status
                raise DownloadError(f"{url} answered HTTP {found}", status=found, transient=_transient_status(found))
            yield response
    except urllib.error.HTTPError as error:
        transient = _transient_status(error.code)
        raise DownloadError(f"{url} answered HTTP {error.code}", status=error.code, transient=transient) from error
    except (OSError, http.client.HTTPException) as error:  # URLError, timeouts, cut connections
        raise DownloadError(f"{url} failed: {error}", transient=True) from error


def fetch_url(url: str, timeout: float = DOWNLOAD_TIMEOUT_S) -> bytes:
    with _open(url, urllib.request.urlopen, timeout=timeout) as response:
        data: bytes = response.read()
    return data


def fetch_dated(url: str, timeout: float = DOWNLOAD_TIMEOUT_S) -> tuple[bytes, datetime]:
    """A whole file and the UTC time the source last wrote it."""
    with _open(url, _NO_REDIRECT.open, timeout=timeout) as response:
        modified = response.headers.get("Last-Modified") or ""
        data: bytes = response.read(MAX_DATED_BYTES + 1)
        cut = len(data) < int(response.headers.get("Content-Length") or 0)
    if len(data) > MAX_DATED_BYTES:
        raise DownloadError(f"{url} answered over {MAX_DATED_BYTES} bytes")
    if cut:
        raise DownloadError(f"{url} was cut", transient=True)
    try:
        return data, parsedate_to_datetime(modified).astimezone(UTC)
    except ValueError:
        raise DownloadError(f"{url} does not say when it was written") from None


def list_folder(url: str, timeout: float = DOWNLOAD_TIMEOUT_S) -> bytes:
    """WebDAV listing of a folder, one level deep."""
    with _open(url, _NO_REDIRECT.open, status=207, method="PROPFIND", timeout=timeout) as response:
        data: bytes = response.read(MAX_LISTING_BYTES + 1)
    if len(data) > MAX_LISTING_BYTES:
        raise DownloadError(f"{url} answered a listing over {MAX_LISTING_BYTES} bytes")
    return data


def download(url: str, target: Path, *, size_bytes: int, etag: str, timeout: float = DOWNLOAD_TIMEOUT_S) -> str:
    """Stream the listed version of a file to `target` and return its SHA-256. Another size or ETag is an error."""
    digest = hashlib.sha256()
    received = 0
    with _open(url, _NO_REDIRECT.open, timeout=timeout) as response:
        if response.headers.get("ETag") != etag:
            raise DownloadError(f"{url} changed after it was listed")
        with target.open("wb") as handle:
            while received <= size_bytes and (chunk := response.read(_CHUNK_BYTES)):
                received += len(chunk)
                digest.update(chunk)
                handle.write(chunk)
    if received != size_bytes:
        # Fewer bytes are a cut connection; more are another file.
        raise DownloadError(f"{url} does not have the listed {size_bytes} bytes", transient=received < size_bytes)
    return digest.hexdigest()


def with_retries[T](
    fetch: Callable[[str], T],
    *,
    delays: Sequence[float],
    on_retry: OnRetry,
    sleep: Callable[[float], None] = time.sleep,
) -> Callable[[str], T]:
    """Try again after each delay while the failure is transient; the last error goes up unchanged."""

    def fetch_with_retries(url: str) -> T:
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


class _RemoteFile(io.RawIOBase):
    """A file on a server that answers byte ranges, read by parts, each one tried again on its own."""

    def __init__(self, url: str, *, delays: Sequence[float], on_retry: OnRetry) -> None:
        self._url = url
        self._retrying = partial(with_retries, delays=delays, on_retry=on_retry)
        self._position = 0
        self._size, self._etag = self._retrying(self._describe)(url)

    def _describe(self, url: str) -> tuple[int, str]:
        with _open(url, _NO_REDIRECT.open, method="HEAD", timeout=PART_TIMEOUT_S) as response:
            size, etag = response.headers.get("Content-Length") or "", response.headers.get("ETag") or ""
        if not size.isdecimal() or not etag:
            raise DownloadError(f"{url} does not say its size or version")
        return int(size), etag

    def _part(self, first: int, last: int, url: str) -> bytes:
        headers = {"Range": f"bytes={first}-{last}"}
        with _open(url, _NO_REDIRECT.open, status=206, timeout=PART_TIMEOUT_S, headers=headers) as response:
            if response.headers.get("ETag") != self._etag:
                raise DownloadError(f"{url} changed while it was read")
            if response.headers.get("Content-Range") != f"bytes {first}-{last}/{self._size}":
                raise DownloadError(f"{url} answered another part of the file")
            data: bytes = response.read(last - first + 1)
        if len(data) != last - first + 1:
            raise DownloadError(f"{url} was cut", transient=True)
        return data

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._position

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        start = {io.SEEK_SET: 0, io.SEEK_CUR: self._position, io.SEEK_END: self._size}[whence]
        if start + offset < 0:
            raise OSError("negative seek position")  # as a local file does; zipfile relies on it
        self._position = start + offset
        return self._position

    def readinto(self, buffer: memoryview[int], /) -> int:  # type: ignore[override]
        size = min(len(buffer), PART_BYTES, self._size - self._position)
        if size <= 0:
            return 0
        first = self._position
        data = self._retrying(partial(self._part, first, first + size - 1))(self._url)
        buffer[:size] = data
        self._position += size
        return size


def open_remote(url: str, *, delays: Sequence[float], on_retry: OnRetry) -> io.BufferedReader:
    """A remote file as a local one. Only the parts that are read are downloaded."""
    return io.BufferedReader(_RemoteFile(url, delays=delays, on_retry=on_retry), PART_BYTES)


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
