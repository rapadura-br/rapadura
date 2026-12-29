"""The office staff job against a made-up open data site (INIT-04 S3)."""

import hashlib
import json
import os
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from rapadura_contracts.package import read_latest
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import Storage, storage_from_uri

from rapadura_ingestion.__main__ import main
from rapadura_ingestion.office_staff_job import MESSAGES
from rapadura_ingestion.person_keys import PersonKeys
from rapadura_ingestion.sources.office_staff import SOURCE_FILE_MESSAGE, STAFF_MESSAGE
from tests.office_staff import staff_file, staff_line

pytestmark = [pytest.mark.integration, pytest.mark.p0]

SECRET = "test-only-" * 4
PREFIX = "ingestion/office_staff/v1"
ANA, BIA = staff_line("Ana Sintética"), staff_line("Bia Sintética")
FIRST, SECOND = "Fri, 18 Dec 2026 04:20:02 GMT", "Sat, 19 Dec 2026 04:20:02 GMT"
Job = Callable[..., tuple[int, list[dict[str, object]]]]


@dataclass
class Site:
    body: bytes
    status: int = 200
    headers: dict[str, str] = field(default_factory=lambda: {"Last-Modified": FIRST})

    def publish(self, modified: str, *lines: str) -> None:
        self.body, self.headers = staff_file(*lines), {"Last-Modified": modified}


@pytest.fixture(params=["file", pytest.param("s3", marks=pytest.mark.s3)])
def storage(request: pytest.FixtureRequest) -> Storage:
    if request.param == "s3":
        request.getfixturevalue("s3_storage_uri")
        return storage_from_uri(os.environ["RAPADURA_STORAGE_URI"], request.getfixturevalue("s3_client"))
    return storage_from_uri(os.environ["RAPADURA_STORAGE_URI"])


@pytest.fixture
def site(monkeypatch: pytest.MonkeyPatch) -> Iterator[Site]:
    served = Site(staff_file(ANA, BIA, staff_line("Servidor Sigiloso", office="")))

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            self.send_response(served.status)
            for name, value in ({"Content-Length": str(len(served.body))} | served.headers).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(served.body)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        monkeypatch.setenv("RAPADURA_OFFICE_STAFF_URL", f"http://127.0.0.1:{server.server_address[1]}/staff.csv")
        monkeypatch.setenv("RAPADURA_PERSON_KEY_SECRET", SECRET)
        monkeypatch.setenv("RAPADURA_DOWNLOAD_RETRY_DELAYS_S", "[]")
        yield served
        server.shutdown()
        thread.join()


@pytest.fixture
def job(storage: Storage, fixed_clock: Callable[[], datetime], capsys: pytest.CaptureFixture[str], site: Site) -> Job:
    def run(suffix: str = "aaaa") -> tuple[int, list[dict[str, object]]]:
        capsys.readouterr()
        code = main(["office-staff"], clock=fixed_clock, hex_source=lambda _size: suffix, storage=storage)
        return code, [json.loads(line) for line in capsys.readouterr().out.splitlines()]

    return run


def _rows(storage: Storage, message: str) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = read_latest(storage, "ingestion", "office_staff").read_table(message).to_pylist()
    return rows


def test_the_staff_of_the_day_becomes_a_package(storage: Storage, job: Job, site: Site) -> None:
    code, events = job()
    assert code == 0, events
    package = read_latest(storage, "ingestion", "office_staff", required_messages=MESSAGES)
    for message in MESSAGES:
        assert package.read_table(message).schema.equals(arrow_schema(message))
    digest = hashlib.sha256(site.body).hexdigest()
    ana, bia = _rows(storage, STAFF_MESSAGE)
    assert ana == {
        "deputy_registration_id": "7",
        "staff_name": "Ana Sintética",
        "name_key": PersonKeys(SECRET).name_key("ANA SINTETICA"),
        "appointed_on": "2026-02-05",
        "history_start_on": "2023-02-01",
        "first_seen_on": "2026-12-18",
        "last_seen_on": "2026-12-18",
        "source_sha256": digest,
        "source_line": 2,
    }
    assert bia["staff_name"] == "Bia Sintética"
    assert _rows(storage, SOURCE_FILE_MESSAGE) == [
        {
            "file_date": "2026-12-18",
            "source_url": os.environ["RAPADURA_OFFICE_STAFF_URL"],
            "size_bytes": len(site.body),
            "sha256": digest,
            "row_count": 3,
            "kept_row_count": 2,
            "fetched_at": "2026-12-18T03:00:00Z",
            "key_id": PersonKeys(SECRET).key_id,
        }
    ]
    stored = json.dumps([_rows(storage, message) for message in MESSAGES] + [package.manifest])
    assert "Sigiloso" not in stored
    assert "P_99" not in stored
    logged = json.dumps(events)
    assert not [private for private in ("Sint", "SINT", "Sigiloso", SECRET) if private in logged]
    assert storage.list("rapadura-raw") == []


def test_who_leaves_stays_in_the_history(storage: Storage, job: Job, site: Site) -> None:
    assert job()[0] == 0
    site.publish(SECOND, BIA)
    assert job("bbbb")[0] == 0
    seen = {row["staff_name"]: (row["first_seen_on"], row["last_seen_on"]) for row in _rows(storage, STAFF_MESSAGE)}
    assert seen == {"Ana Sintética": ("2026-12-18", "2026-12-18"), "Bia Sintética": ("2026-12-18", "2026-12-19")}
    files = {row["file_date"]: row["sha256"] for row in _rows(storage, SOURCE_FILE_MESSAGE)}
    assert list(files) == ["2026-12-18", "2026-12-19"]
    assert all(files[row["last_seen_on"]] == row["source_sha256"] for row in _rows(storage, STAFF_MESSAGE))


@pytest.mark.parametrize("problem", ["same", "older"])
def test_a_file_already_read_or_older_writes_nothing(storage: Storage, job: Job, site: Site, problem: str) -> None:
    assert job()[0] == 0
    if problem == "older":
        site.publish("Thu, 17 Dec 2026 04:20:02 GMT", BIA)
    before = storage.list(PREFIX)
    code, events = job("bbbb")
    assert (code, storage.list(PREFIX)) == (0, before)
    assert "nothing_changed" in [event["event"] for event in events]


def test_another_secret_makes_every_key_again(
    storage: Storage, job: Job, site: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert job()[0] == 0
    site.publish(SECOND, BIA)
    monkeypatch.setenv("RAPADURA_PERSON_KEY_SECRET", SECRET[::-1])
    assert job("bbbb")[0] == 0
    keys = PersonKeys(SECRET[::-1])
    assert [row["name_key"] for row in _rows(storage, STAFF_MESSAGE)] == [
        keys.name_key("ANA SINTETICA"),
        keys.name_key("BIA SINTETICA"),
    ]
    assert {row["key_id"] for row in _rows(storage, SOURCE_FILE_MESSAGE)} == {keys.key_id}


@pytest.mark.parametrize("problem", ["missing", "redirect", "cut", "undated", "bad-date", "format", "damaged-history"])
def test_a_broken_source_keeps_the_last_package(storage: Storage, job: Job, site: Site, problem: str) -> None:
    assert job()[0] == 0
    site.publish(SECOND, BIA)
    if problem == "missing":
        site.status = 404
    elif problem == "redirect":
        site.status = 302
        site.headers["Location"] = os.environ["RAPADURA_OFFICE_STAFF_URL"]
    elif problem == "cut":
        site.headers["Content-Length"] = str(len(site.body) + 1)
    elif problem == "undated":
        site.headers = {}
    elif problem == "bad-date":
        site.headers["Last-Modified"] = "yesterday"
    elif problem == "format":
        site.body = b"<html></html>"
    else:
        [table] = [key for key in storage.list(PREFIX) if key.endswith("staff_members.parquet")]
        storage.write(table, b"damaged")
    before = {key: storage.read(key) for key in storage.list(PREFIX)}
    code, events = job("bbbb")
    assert code == 1
    expected = {"format": "schema_mismatch", "damaged-history": "run_failed"}.get(problem, "download_failed")
    assert events[-1]["event"] == expected
    assert {key: storage.read(key) for key in storage.list(PREFIX)} == before
