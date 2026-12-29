"""Made-up deputies and donations, and a server that answers byte ranges, as the TSE one does."""

import hashlib
import io
import zipfile
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler

_DEPUTY_HEADER = ["uri", "nome", "nomeCivil", "cpf"]
_HEADER = [
    "DT_GERACAO",
    "AA_ELEICAO",
    "SG_UF",
    "DS_CARGO",
    "SQ_CANDIDATO",
    "NM_CANDIDATO",
    "NR_CPF_CANDIDATO",
    "DS_ORIGEM_RECEITA",
    "DS_NATUREZA_RECEITA",
    "NR_CPF_CNPJ_DOADOR",
    "NM_DOADOR",
    "NM_DOADOR_RFB",
    "SQ_RECEITA",
    "DT_RECEITA",
    "VR_RECEITA",
]
PEOPLE = "Recursos de pessoas físicas"


def _line(fields: list[str]) -> str:
    return ";".join(f'"{value}"' for value in fields)


def deputies_file(names: dict[str, str]) -> bytes:
    rows = [
        _line([f"https://dadosabertos.camara.leg.br/api/v2/deputados/{deputy}", "Apelido", name, ""])
        for deputy, name in names.items()
    ]
    return ("\ufeff" + "\r\n".join([_line(_DEPUTY_HEADER), *rows]) + "\r\n").encode()


def donation(**changes: str) -> dict[str, str]:
    """One line of the file, for the 2026 election; `changes` are column values."""
    line = dict.fromkeys(_HEADER, "") | {
        "DT_GERACAO": "28/12/2026",
        "AA_ELEICAO": "2026",
        "SG_UF": "SP",
        "DS_CARGO": "Deputado Federal",
        "SQ_CANDIDATO": "250001",
        "NM_CANDIDATO": "RUI SINTETICO DA SILVA",
        "NR_CPF_CANDIDATO": "-9",
        "DS_ORIGEM_RECEITA": PEOPLE,
        "DS_NATUREZA_RECEITA": "FINANCEIRO",
        "NR_CPF_CNPJ_DOADOR": "00012345600",
        "NM_DOADOR": "DOADORA",
        "NM_DOADOR_RFB": "DORA SINTÉTICA",
        "SQ_RECEITA": "9001",
        "DT_RECEITA": "15/09/2026",
        "VR_RECEITA": "1500,5",
    }
    assert changes.keys() <= line.keys()
    return line | changes


def donations_file(*lines: dict[str, str]) -> bytes:
    text = "\n".join([_line(_HEADER), *(_line(list(line.values())) for line in lines)]) + "\n"
    return text.encode("cp1252")


def donations_zip(year: int, content: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr(zipfile.ZipInfo("leiame.pdf"), b"%PDF")
        info = zipfile.ZipInfo(f"receitas_candidatos_{year}_BRASIL.csv")
        info.compress_type = zipfile.ZIP_DEFLATED
        bundle.writestr(info, content)
    return buffer.getvalue()


@dataclass
class RangeSite:
    """Files by name. `stalls` cuts that many answers short; `ignores_ranges` and `changing` break the protocol."""

    files: dict[str, bytes] = field(default_factory=dict)
    stalls: int = 0
    ignores_ranges: bool = False
    changing: bool = False
    served: int = 0

    def handler(self) -> type[BaseHTTPRequestHandler]:
        return type("Handler", (_RangeHandler,), {"site": self})


class _RangeHandler(BaseHTTPRequestHandler):
    site: RangeSite

    def log_message(self, format: str, *args: object) -> None:
        return

    def do_HEAD(self) -> None:
        data = self._file()
        if data is not None:
            self._answer(200, data, len(data))

    def do_GET(self) -> None:
        data = self._file()
        if data is None:
            return
        asked = self.headers["Range"]
        if not asked or self.site.ignores_ranges:
            self._answer(200, data, len(data))
            self.wfile.write(data)
            return
        first, last = (int(value) for value in asked.removeprefix("bytes=").split("-"))
        part = data[first : last + 1]
        self._answer(206, data, len(part), f"bytes {first}-{last}/{len(data)}")
        if self.site.stalls:
            self.site.stalls -= 1
            part = part[:-1]
        self.wfile.write(part)
        self.site.served += len(part)

    def _file(self) -> bytes | None:
        data = self.site.files.get(self.path.rsplit("/", 1)[-1])
        if data is None:
            self.send_error(404)
        return data

    def _answer(self, status: int, data: bytes, length: int, content_range: str = "") -> None:
        version = "another" if self.site.changing and status == 206 else hashlib.sha256(data).hexdigest()[:16]
        self.send_response(status)
        self.send_header("Content-Length", str(length))
        self.send_header("ETag", f'"{version}"')
        if content_range:
            self.send_header("Content-Range", content_range)
        self.end_headers()
