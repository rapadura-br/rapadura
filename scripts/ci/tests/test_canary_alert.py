"""canary_alert.py against a fake GitHub API on 127.0.0.1 (E04-REQ-02 to 04, INV-6). No real network."""

import json
import sys
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import canary_alert

REPO = "rapadura-br/rapadura"
RUN_URL = f"https://github.com/{REPO}/actions/runs/42"
SOURCE_TEXT = "SECRET SUPPLIER NAME 123.456.789-00"


@dataclass
class FakeGitHub:
    """In-memory issues; records every request as (method, path, payload)."""

    issues: list[dict] = field(default_factory=list)
    calls: list[tuple[str, str, object]] = field(default_factory=list)
    label_exists: bool = False
    fail_with: int | None = None
    url: str = ""

    def writes(self) -> list[tuple[str, str, object]]:
        return [call for call in self.calls if call[0] != "GET"]


def _handler(fake: FakeGitHub) -> type[BaseHTTPRequestHandler]:
    prefix = f"/repos/{REPO}"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: object) -> None:
            pass

        def _reply(self, status: int, body: object = None) -> None:
            data = b"" if body is None else json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _handle(self, method: str) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length)) if length else None
            fake.calls.append((method, self.path, payload))
            if fake.fail_with is not None:
                return self._reply(fake.fail_with)
            if self.headers.get("Authorization") != "Bearer test-token":
                return self._reply(401)
            path = self.path.removeprefix(prefix)
            if method == "GET" and path.startswith("/issues?"):
                assert "labels=canary" in path and "state=open" in path
                return self._reply(200, [i for i in fake.issues if i["state"] == "open"])
            if method == "POST" and path == "/labels":
                status = 422 if fake.label_exists else 201
                fake.label_exists = True
                return self._reply(status, {"name": "canary"})
            if method == "POST" and path == "/issues":
                issue = {"number": 100 + len(fake.issues), "state": "open", "created_at": "2026-12-22T05:00:00Z"}
                fake.issues.append(issue)
                return self._reply(201, issue)
            if method == "POST" and path.endswith("/comments"):
                return self._reply(201, {"id": 1})
            if method == "PATCH" and path.startswith("/issues/"):
                number = int(path.rsplit("/", 1)[1])
                for issue in fake.issues:
                    if issue["number"] == number:
                        issue["state"] = payload["state"]
                return self._reply(200, {"number": number})
            return self._reply(404)

        def do_GET(self) -> None:
            self._handle("GET")

        def do_POST(self) -> None:
            self._handle("POST")

        def do_PATCH(self) -> None:
            self._handle("PATCH")

    return Handler


@pytest.fixture
def github() -> Iterator[FakeGitHub]:
    fake = FakeGitHub()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(fake))
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
    thread.start()
    fake.url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        yield fake
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def _env(fake: FakeGitHub) -> dict[str, str]:
    return {
        "GITHUB_API_URL": fake.url,
        "GITHUB_REPOSITORY": REPO,
        "GITHUB_TOKEN": "test-token",
        "GITHUB_SERVER_URL": "https://github.com",
        "GITHUB_RUN_ID": "42",
    }


def _log(tmp_path: Path, *records: dict) -> Path:
    path = tmp_path / "canary.log"
    lines = ["not json: docker pull output", *(json.dumps(r) for r in records)]
    path.write_text("\n".join(lines) + "\n")
    return path


def _schema_mismatch() -> dict:
    return {
        "ts": "2026-12-22T05:00:01Z",
        "level": "error",
        "service": "ingestion",
        "run_id": "r1",
        "event": "schema_mismatch",
        "year": 2026,
        "column": "extraColumn",
        "line": None,
        "error": f"CEAP header has an unexpected column {SOURCE_TEXT}",
        "value": SOURCE_TEXT,
    }


def _run(fake: FakeGitHub, tmp_path: Path, exit_code: int, *records: dict) -> int:
    log = _log(tmp_path, *records)
    return canary_alert.main(["canary_alert.py", "--exit-code", str(exit_code), "--log", str(log)], _env(fake))


def _open(number: int, created_at: str, **extra: object) -> dict:
    return {"number": number, "state": "open", "created_at": created_at, **extra}


def test_first_failure_opens_issue(github: FakeGitHub, tmp_path: Path) -> None:
    assert _run(github, tmp_path, 1, _schema_mismatch()) == 0
    created = [c for c in github.writes() if c[:2] == ("POST", f"/repos/{REPO}/issues")]
    assert len(created) == 1
    assert created[0][2]["labels"] == ["canary"]
    assert created[0][2]["title"] == canary_alert.TITLE
    assert ("POST", f"/repos/{REPO}/labels") in [c[:2] for c in github.writes()]


def test_existing_label_is_not_an_error(github: FakeGitHub, tmp_path: Path) -> None:
    github.label_exists = True
    assert _run(github, tmp_path, 1, _schema_mismatch()) == 0
    assert [i["number"] for i in github.issues] == [100]


def test_second_failure_comments_on_open_issue(github: FakeGitHub, tmp_path: Path) -> None:
    github.issues.append(_open(7, "2026-12-20T05:00:00Z"))
    assert _run(github, tmp_path, 1, _schema_mismatch()) == 0
    assert [c[:2] for c in github.writes()] == [("POST", f"/repos/{REPO}/issues/7/comments")]
    assert len(github.issues) == 1


def test_comment_goes_to_oldest_issue_and_skips_pull_requests(github: FakeGitHub, tmp_path: Path) -> None:
    github.issues += [
        _open(3, "2026-12-01T05:00:00Z", pull_request={"url": "x"}),
        _open(9, "2026-12-21T05:00:00Z"),
        _open(8, "2026-12-20T05:00:00Z"),
    ]
    assert _run(github, tmp_path, 1, _schema_mismatch()) == 0
    assert [c[:2] for c in github.writes()] == [("POST", f"/repos/{REPO}/issues/8/comments")]


def test_only_pull_request_with_label_opens_new_issue(github: FakeGitHub, tmp_path: Path) -> None:
    github.issues.append(_open(3, "2026-12-01T05:00:00Z", pull_request={"url": "x"}))
    assert _run(github, tmp_path, 1, _schema_mismatch()) == 0
    assert ("POST", f"/repos/{REPO}/issues") in [c[:2] for c in github.writes()]


def test_success_closes_open_issue(github: FakeGitHub, tmp_path: Path) -> None:
    github.issues.append(_open(7, "2026-12-20T05:00:00Z"))
    assert _run(github, tmp_path, 0, {"event": "run_finished"}) == 0
    writes = github.writes()
    assert writes[0][:2] == ("POST", f"/repos/{REPO}/issues/7/comments")
    assert RUN_URL in writes[0][2]["body"]
    assert writes[1] == ("PATCH", f"/repos/{REPO}/issues/7", {"state": "closed", "state_reason": "completed"})
    assert github.issues[0]["state"] == "closed"


def test_success_without_issue_writes_nothing(github: FakeGitHub, tmp_path: Path) -> None:
    assert _run(github, tmp_path, 0, {"event": "run_finished"}) == 0
    assert github.writes() == []
    assert len(github.calls) == 1


def test_api_error_fails_the_script(github: FakeGitHub, tmp_path: Path) -> None:
    github.fail_with = 500
    assert _run(github, tmp_path, 1, _schema_mismatch()) == 1


def test_missing_token_fails_the_script(github: FakeGitHub, tmp_path: Path) -> None:
    env = _env(github)
    del env["GITHUB_TOKEN"]
    log = _log(tmp_path, _schema_mismatch())
    assert canary_alert.main(["canary_alert.py", "--exit-code", "1", "--log", str(log)], env) == 1
    assert github.calls == []


def test_issue_body_keeps_only_allowed_fields(github: FakeGitHub, tmp_path: Path) -> None:
    assert _run(github, tmp_path, 1, _schema_mismatch()) == 0
    body = next(c[2]["body"] for c in github.writes() if c[:2] == ("POST", f"/repos/{REPO}/issues"))
    assert body == (
        "The nightly canary of the CEAP ingestion failed.\n"
        "\n"
        "- event: `schema_mismatch`\n"
        "- year: 2026\n"
        "- column: `extraColumn`\n"
        "- line: (none)\n"
        f"- run: {RUN_URL}\n"
    )
    assert SOURCE_TEXT not in body


def test_column_with_source_text_is_not_shown() -> None:
    record = {**_schema_mismatch(), "column": SOURCE_TEXT, "line": 12}
    failure = canary_alert.parse_failure(json.dumps(record))
    assert failure == canary_alert.Failure("schema_mismatch", "2026", "(not shown)", "12")


def test_non_integer_year_and_line_are_dropped() -> None:
    record = {"event": "download_failed", "year": SOURCE_TEXT, "line": True, "status": 503}
    assert canary_alert.parse_failure(json.dumps(record)) == canary_alert.Failure(
        "download_failed", "(none)", "(none)", "(none)"
    )


def test_log_without_known_event_is_unknown() -> None:
    log = "\n".join([json.dumps({"event": SOURCE_TEXT, "column": "x"}), "garbage", json.dumps([1, 2])])
    assert canary_alert.parse_failure(log) == canary_alert.Failure("unknown", "(none)", "(none)", "(none)")


def test_missing_log_still_alerts_as_unknown(github: FakeGitHub, tmp_path: Path) -> None:
    missing = tmp_path / "absent.log"
    assert canary_alert.main(["canary_alert.py", "--exit-code", "1", "--log", str(missing)], _env(github)) == 0
    body = next(c[2]["body"] for c in github.writes() if c[:2] == ("POST", f"/repos/{REPO}/issues"))
    assert "- event: `unknown`" in body


def test_run_link_comes_from_environment_not_log() -> None:
    env = {"GITHUB_SERVER_URL": "https://github.com/", "GITHUB_REPOSITORY": REPO, "GITHUB_RUN_ID": "42"}
    assert canary_alert.run_url(env) == RUN_URL
