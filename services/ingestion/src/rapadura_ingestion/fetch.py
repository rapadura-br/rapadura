"""Thin HTTP edge: download a CEAP zip and extract its single CSV (AD-25)."""

from __future__ import annotations

import http.client
import io
import urllib.request
import zipfile
from urllib.parse import urlparse

from rapadura_ingestion.sources.ceap import SchemaMismatch

DOWNLOAD_TIMEOUT_S = 300.0


class DownloadError(RuntimeError):
    """Network failure or HTTP status other than 200. Story 1.2 maps it to `download_failed`."""


def fetch_url(url: str, timeout: float = DOWNLOAD_TIMEOUT_S) -> bytes:
    if urlparse(url).scheme not in {"http", "https"}:
        raise DownloadError(f"refusing to fetch a non-HTTP URL: {url}")
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310 - scheme checked above
            if response.status != 200:
                raise DownloadError(f"{url} answered HTTP {response.status}")
            data: bytes = response.read()
    except (OSError, http.client.HTTPException) as error:  # URLError, timeouts, cut connections
        raise DownloadError(f"{url} failed: {error}") from error
    return data


def extract_csv(archive: bytes) -> bytes:
    """Return the bytes of the only CSV in the zip; anything else is a format change."""
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
            members = [info for info in bundle.infolist() if not info.is_dir()]
            if len(members) != 1 or not members[0].filename.lower().endswith(".csv"):
                names = [info.filename for info in members]
                raise SchemaMismatch(f"zip must hold exactly one CSV, found {names}")
            return bundle.read(members[0])
    except zipfile.BadZipFile as error:
        raise SchemaMismatch("download is not a zip file") from error
