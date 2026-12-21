"""Shared input for the ingestion tests: `fixtures/ceap/` zipped and served over local HTTP (no network, R-021)."""

import threading
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


class _AnyYearHandler(_QuietHandler):
    def do_GET(self) -> None:
        self.path = "/Ano-2026.csv.zip"
        super().do_GET()


@contextmanager
def _serve(handler: type[_QuietHandler], site: Path) -> Iterator[str]:
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(handler, directory=str(site))) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        yield f"http://127.0.0.1:{server.server_address[1]}"
        server.shutdown()
        thread.join()


@pytest.fixture
def ceap_server(ceap_fixture_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Serve `Ano-<year>.csv.zip` as the Câmara does; export and return RAPADURA_CEAP_BASE_URL."""
    site = tmp_path / "site"
    site.mkdir()
    for source in ceap_fixture_dir.glob("Ano-*.csv"):
        with zipfile.ZipFile(site / f"{source.name}.zip", "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.write(source, source.name)
    with _serve(_QuietHandler, site) as base_url:
        monkeypatch.setenv("RAPADURA_CEAP_BASE_URL", base_url)
        yield base_url


@pytest.fixture
def any_year_server(ceap_server: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Like `ceap_server`, but every `Ano-<year>.csv.zip` is the 2026 fixture: for runs on the real clock."""
    with _serve(_AnyYearHandler, tmp_path / "site") as base_url:
        monkeypatch.setenv("RAPADURA_CEAP_BASE_URL", base_url)
        yield base_url
