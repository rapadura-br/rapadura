"""Open, comment on or close the `canary` issue after the nightly ingestion run (E04-REQ-02 to 04).

Usage: python3 scripts/ci/canary_alert.py --exit-code <code> --log <ingestion-log.jsonl>
Environment: GITHUB_TOKEN, GITHUB_REPOSITORY, GITHUB_RUN_ID, GITHUB_SERVER_URL and GITHUB_API_URL (set by Actions).

INV-6: the issue text carries only the event, year, column, line number and the run link. The `error` message and
every other log field may hold source values, so they never reach it. Stdlib only: it runs on the runner's python3.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

LABEL = "canary"
TITLE = "Nightly canary of the CEAP ingestion failed"
# Closed list: any other event name is shown as `unknown`, so the log cannot inject text through it.
KNOWN_EVENTS = ("schema_mismatch", "download_failed", "run_failed")
UNKNOWN_EVENT = "unknown"
NONE = "(none)"
NOT_SHOWN = "(not shown)"
_COLUMN = re.compile(r"[A-Za-z0-9_]{1,64}")
TIMEOUT_S = 30.0


class ApiError(RuntimeError):
    pass


@dataclass(frozen=True)
class Failure:
    event: str
    year: str
    column: str
    line: str


def _number(value: object) -> str:
    # bool is an int subclass; a JSON true is not a year.
    return str(value) if type(value) is int else NONE


def _column(value: object) -> str:
    if value is None:
        return NONE
    if isinstance(value, str) and _COLUMN.fullmatch(value):
        return value
    return NOT_SHOWN


def parse_failure(log_text: str) -> Failure:
    """The last failure event of the log, reduced to the allowed fields."""
    found: dict[str, object] | None = None
    for raw in log_text.splitlines():
        try:
            record = json.loads(raw)
        except ValueError:
            continue
        if isinstance(record, dict) and record.get("event") in KNOWN_EVENTS:
            found = record
    if found is None:
        return Failure(UNKNOWN_EVENT, NONE, NONE, NONE)
    return Failure(
        str(found["event"]), _number(found.get("year")), _column(found.get("column")), _number(found.get("line"))
    )


def run_url(env: dict[str, str]) -> str:
    """Built from the Actions environment, never from the log."""
    server = env.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
    return f"{server}/{env['GITHUB_REPOSITORY']}/actions/runs/{env['GITHUB_RUN_ID']}"


def failure_body(failure: Failure, url: str) -> str:
    column = failure.column if failure.column in (NONE, NOT_SHOWN) else f"`{failure.column}`"
    return (
        "The nightly canary of the CEAP ingestion failed.\n"
        "\n"
        f"- event: `{failure.event}`\n"
        f"- year: {failure.year}\n"
        f"- column: {column}\n"
        f"- line: {failure.line}\n"
        f"- run: {url}\n"
    )


def recovery_body(url: str) -> str:
    return f"The nightly canary of the CEAP ingestion passed again: {url}\n"


class GitHub:
    def __init__(self, api_url: str, repository: str, token: str) -> None:
        self._base = f"{api_url.rstrip('/')}/repos/{repository}"
        self._token = token

    def request(self, method: str, path: str, payload: dict[str, object] | None = None) -> tuple[int, object]:
        data = None if payload is None else json.dumps(payload).encode()
        request = urllib.request.Request(f"{self._base}{path}", data=data, method=method)  # noqa: S310 - API URL from Actions
        request.add_header("Accept", "application/vnd.github+json")
        request.add_header("Authorization", f"Bearer {self._token}")
        request.add_header("X-GitHub-Api-Version", "2022-11-28")
        if data is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:  # noqa: S310
                body = response.read()
                return response.status, json.loads(body) if body else None
        except urllib.error.HTTPError as error:
            return error.code, None
        except OSError as error:
            raise ApiError(f"{method} {path} failed: {error}") from error

    def expect(
        self, method: str, path: str, payload: dict[str, object] | None = None, ok: tuple[int, ...] = ()
    ) -> object:
        status, body = self.request(method, path, payload)
        if not (200 <= status < 300 or status in ok):
            raise ApiError(f"{method} {path} answered HTTP {status}")
        return body

    def ensure_label(self) -> None:
        # 422 = the label already exists.
        self.expect("POST", "/labels", {"name": LABEL, "color": "d93f0b"}, ok=(422,))

    def open_issue(self) -> int | None:
        """The oldest open issue with the label; pull requests share the endpoint and are skipped."""
        items = self.expect("GET", f"/issues?labels={quote(LABEL)}&state=open&sort=created&direction=asc&per_page=100")
        if not isinstance(items, list):
            raise ApiError("issue list is not a JSON array")
        issues = [item for item in items if isinstance(item, dict) and "pull_request" not in item]
        if not issues:
            return None
        return int(min(issues, key=lambda item: (str(item.get("created_at", "")), int(item["number"])))["number"])


def alert(github: GitHub, exit_code: int, log_text: str, url: str) -> str:
    """Apply the rules and return what was done."""
    issue = github.open_issue()
    if exit_code == 0:
        if issue is None:
            return "passed, no open canary issue"
        github.expect("POST", f"/issues/{issue}/comments", {"body": recovery_body(url)})
        github.expect("PATCH", f"/issues/{issue}", {"state": "closed", "state_reason": "completed"})
        return f"passed, closed issue #{issue}"
    body = failure_body(parse_failure(log_text), url)
    if issue is not None:
        github.expect("POST", f"/issues/{issue}/comments", {"body": body})
        return f"failed, commented on issue #{issue}"
    github.ensure_label()
    created = github.expect("POST", "/issues", {"title": TITLE, "body": body, "labels": [LABEL]})
    number = created.get("number") if isinstance(created, dict) else None
    return f"failed, opened issue #{number}"


def main(argv: list[str], env: dict[str, str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="canary_alert.py")
    parser.add_argument("--exit-code", type=int, required=True)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args(argv[1:])
    env = dict(os.environ) if env is None else env
    try:
        log_text = args.log.read_text(encoding="utf-8", errors="replace") if args.log.exists() else ""
        github = GitHub(
            env.get("GITHUB_API_URL", "https://api.github.com"), env["GITHUB_REPOSITORY"], env["GITHUB_TOKEN"]
        )
        outcome = alert(github, args.exit_code, log_text, run_url(env))
    except KeyError as error:
        sys.stderr.write(f"canary-alert: missing environment variable {error}\n")
        return 1
    except ApiError as error:
        sys.stderr.write(f"canary-alert: {error}\n")
        return 1
    sys.stdout.write(f"canary-alert: {outcome}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
