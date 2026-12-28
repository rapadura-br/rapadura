"""A made-up Receita share: the WebDAV folders the partners job reads, on a local server."""

import hashlib
import io
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler


def csv_line(
    root: str,
    *,
    name: str,
    kind: str = "2",
    digits: str = "000000",
    document: str | None = None,
    role: str = "22",
    since: str = "20190501",
) -> bytes:
    masked = document if document is not None else f"***{digits}**"
    fields = [root, kind, name, masked, role, since, "", "***000000**", "REPRESENTANTE SINTETICO", "00", "4"]
    return (";".join(f'"{value}"' for value in fields) + "\r\n").encode("latin-1")


def archive(content: bytes, member: str = "K1.SOCIOCSV") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr(zipfile.ZipInfo(member), content)
    return buffer.getvalue()


def listing(folder: str, entries: Iterable[tuple[str, int, str]]) -> bytes:
    rows = "".join(
        f"<d:response><d:href>/share/{folder}{name}</d:href><d:propstat><d:prop>"
        f"<d:getcontentlength>{size}</d:getcontentlength><d:getetag>{etag}</d:getetag>"
        f"</d:prop></d:propstat></d:response>"
        for name, size, etag in entries
    )
    return f'<?xml version="1.0"?><d:multistatus xmlns:d="DAV:">{rows}</d:multistatus>'.encode()


@dataclass
class ReceitaSite:
    """Files by month. `served` replaces the bytes of a download, and `redirects` its answer, but not the listing."""

    months: dict[str, dict[str, bytes]]
    served: dict[str, bytes] = field(default_factory=dict)
    redirects: dict[str, str] = field(default_factory=dict)
    downloads: list[str] = field(default_factory=list)

    @staticmethod
    def etag(data: bytes) -> str:
        return f'"{hashlib.sha256(data).hexdigest()[:32]}"'

    def folder(self, path: str) -> bytes | None:
        month = path.strip("/")
        if not month:
            return listing("", [(f"{name}/", 0, "") for name in self.months])
        if month not in self.months:
            return None
        return listing(f"{month}/", [(name, len(data), self.etag(data)) for name, data in self.months[month].items()])


class ReceitaHandler(BaseHTTPRequestHandler):
    site: ReceitaSite

    def log_message(self, format: str, *args: object) -> None:
        return

    def do_PROPFIND(self) -> None:
        body = self.site.folder(self.path)
        if body is None or self.headers["Depth"] != "1":
            self.send_error(404)
            return
        self._answer(207, body, "")

    def do_GET(self) -> None:
        month, _, name = self.path.strip("/").partition("/")
        if name in self.site.redirects:
            self.send_response(302)
            self.send_header("Location", self.site.redirects[name])
            self.end_headers()
            return
        listed = self.site.months[month][name]
        self.site.downloads.append(name)
        self._answer(200, self.site.served.get(name, listed), self.site.etag(listed))

    def _answer(self, status: int, body: bytes, etag: str) -> None:
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("ETag", etag)
        self.end_headers()
        self.wfile.write(body)
