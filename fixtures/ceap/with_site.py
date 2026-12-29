"""Run a command against a local copy of the Câmara site made from `fixtures/ceap`, with no external network.

Usage: python3 fixtures/ceap/with_site.py just run-pipeline
The command gets RAPADURA_CEAP_BASE_URL, and its exit code becomes ours. Every year has a file, so the run does not
depend on the date: a year without its own fixture reuses the newest one. Stdlib only.
"""

from __future__ import annotations

import csv
import io
import os
import re
import subprocess
import sys
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent
ARCHIVE_PATH = re.compile(r"/Ano-([0-9]{4})\.csv\.zip")

# The real rows have no Indício. This synthetic deputy gets one per year: the check digits of the supplier are wrong.
SYNTHETIC_EXPENSE = {
    "txNomeParlamentar": "Fixture Deputy 001",
    "cpf": "",
    "ideCadastro": "001",
    "nuCarteiraParlamentar": "",
    "sgUF": "NA",
    "sgPartido": "",
    "txtFornecedor": "Fixture Supplier",
    "txtCNPJCPF": "012.345.670/0019-6",
    "txtNumero": "123",
    "txtPassageiro": "",
    "numLote": "",
    "nuDeputadoId": "90001",
    "ideDocumento": "700",
    "urlDocumento": "",
}


def yearly_csv(year: int) -> bytes:
    own = FIXTURES / f"Ano-{year}.csv"
    source = own if own.exists() else max(FIXTURES.glob("Ano-*.csv"))
    with source.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter=";"))
    rows.append(rows[0] | SYNTHETIC_EXPENSE)
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\n")
    writer.writeheader()
    # The ingestion refuses a row of another year.
    writer.writerows(row | {"numAno": str(year)} for row in rows)
    return out.getvalue().encode("utf-8-sig")


class SiteHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        match = ARCHIVE_PATH.fullmatch(self.path)
        if match is None:
            self.send_error(404)
            return
        year = int(match[1])
        body = io.BytesIO()
        with zipfile.ZipFile(body, "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr(f"Ano-{year}.csv", yearly_csv(year))
        self.send_response(200)
        self.send_header("Content-Length", str(len(body.getvalue())))
        self.end_headers()
        self.wfile.write(body.getvalue())

    def log_message(self, format: str, *args: object) -> None:
        return


def main(command: list[str]) -> int:
    if not command:
        sys.stderr.write("usage: with_site.py <command> [argument ...]\n")
        return 2
    with ThreadingHTTPServer(("127.0.0.1", 0), SiteHandler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            return subprocess.run(command, env=os.environ | {"RAPADURA_CEAP_BASE_URL": url}).returncode
        finally:
            server.shutdown()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
