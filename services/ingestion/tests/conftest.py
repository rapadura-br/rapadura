"""Shared input for the ingestion tests: `fixtures/ceap/` zipped and served over local HTTP (no network, R-021)."""

import io
import threading
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import pytest


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


@dataclass
class CeapSite:
    """The served folder: rewrite a year's CSV, withdraw it, or make it answer another HTTP status."""

    root: Path
    failures: dict[int, int] = field(default_factory=dict)

    def _zip(self, year: int) -> Path:
        return self.root / f"Ano-{year}.csv.zip"

    def read(self, year: int) -> bytes:
        with zipfile.ZipFile(self._zip(year)) as bundle:
            return bundle.read(f"Ano-{year}.csv")

    def publish(self, year: int, csv: bytes) -> None:
        with zipfile.ZipFile(self._zip(year), "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr(f"Ano-{year}.csv", csv)

    def withdraw(self, year: int) -> None:
        self._zip(year).unlink()


def in_year(csv: bytes, year: int) -> bytes:
    """The 2026 fixture as if it were the file of `year`: the parser checks `numAno` of every row (AD-26)."""
    rows = [line.split(b";") for line in csv.splitlines(keepends=True)]
    column = rows[0].index(b'"numAno"')
    for row in rows[1:]:
        assert row[column] == b'"2026"'
        row[column] = f'"{year}"'.encode()
    return b"".join(b";".join(row) for row in rows)


class _AnyYearHandler(_QuietHandler):
    def do_GET(self) -> None:
        year = int(self.path.removeprefix("/Ano-").removesuffix(".csv.zip"))
        with zipfile.ZipFile(Path(self.directory) / "Ano-2026.csv.zip") as bundle:
            csv = in_year(bundle.read("Ano-2026.csv"), year)
        body = io.BytesIO()
        with zipfile.ZipFile(body, "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr(f"Ano-{year}.csv", csv)
        self.send_response(200)
        self.send_header("Content-Length", str(len(body.getvalue())))
        self.end_headers()
        self.wfile.write(body.getvalue())


class _SiteHandler(_QuietHandler):
    failures: ClassVar[dict[int, int]] = {}

    def do_GET(self) -> None:
        for year, status in self.failures.items():
            if self.path == f"/Ano-{year}.csv.zip":
                self.send_error(status)
                return
        super().do_GET()


@contextmanager
def _serve(handler: type[_QuietHandler], site: Path) -> Iterator[str]:
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(handler, directory=str(site))) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        yield f"http://127.0.0.1:{server.server_address[1]}"
        server.shutdown()
        thread.join()


@pytest.fixture(autouse=True)
def _no_retry_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    """Retries still happen in every test, with no wait between them (production waits 10 s, then 60 s)."""
    monkeypatch.setenv("RAPADURA_DOWNLOAD_RETRY_DELAYS_S", "[0, 0]")


@pytest.fixture
def ceap_site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> CeapSite:
    """Handle on what `ceap_server` serves; request both."""
    site = CeapSite(tmp_path / "site")
    monkeypatch.setattr(_SiteHandler, "failures", site.failures)
    return site


@pytest.fixture
def ceap_server(ceap_fixture_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Serve `Ano-<year>.csv.zip` as the Câmara does; export and return RAPADURA_CEAP_BASE_URL."""
    site = tmp_path / "site"
    site.mkdir()
    for source in ceap_fixture_dir.glob("Ano-*.csv"):
        with zipfile.ZipFile(site / f"{source.name}.zip", "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.write(source, source.name)
    with _serve(_SiteHandler, site) as base_url:
        monkeypatch.setenv("RAPADURA_CEAP_BASE_URL", base_url)
        yield base_url


@pytest.fixture
def any_year_server(ceap_server: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Like `ceap_server`, but every `Ano-<year>.csv.zip` is the 2026 fixture: for runs on the real clock."""
    with _serve(_AnyYearHandler, tmp_path / "site") as base_url:
        monkeypatch.setenv("RAPADURA_CEAP_BASE_URL", base_url)
        yield base_url
