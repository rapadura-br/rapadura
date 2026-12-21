"""HTTP and zip edges, against a local server only (R-021)."""

import io
import zipfile

import pytest

from rapadura_ingestion.fetch import DownloadError, extract_csv, fetch_url
from rapadura_ingestion.sources.ceap import SchemaMismatch

pytestmark = pytest.mark.integration


def _zip(*names: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        for name in names:
            bundle.writestr(name, b"data")
    return buffer.getvalue()


def test_missing_file_is_a_download_error(ceap_server: str) -> None:
    with pytest.raises(DownloadError, match="404"):
        fetch_url(f"{ceap_server}/Ano-1999.csv.zip")


def test_non_http_urls_are_refused() -> None:
    with pytest.raises(DownloadError, match="non-HTTP"):
        fetch_url("file:///etc/hosts")


def test_the_only_csv_is_extracted() -> None:
    assert extract_csv(_zip("Ano-2026.csv")) == b"data"


@pytest.mark.parametrize("archive", [b"not a zip", _zip(), _zip("a.csv", "b.csv"), _zip("a.txt")])
def test_any_other_archive_is_a_schema_mismatch(archive: bytes) -> None:
    with pytest.raises(SchemaMismatch):
        extract_csv(archive)
