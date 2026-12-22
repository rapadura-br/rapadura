"""Text checks on canary.yml and security.yml (E04-REQ-01, E04-REQ-07, INV-7). Stdlib only, no YAML parser."""

import os
import re
import subprocess
from pathlib import Path

import pytest

WORKFLOWS = Path(__file__).resolve().parents[3] / ".github" / "workflows"
CANARY = (WORKFLOWS / "canary.yml").read_text()
SECURITY = (WORKFLOWS / "security.yml").read_text()


def _block(text: str, key: str, indent: int) -> str:
    """Lines under `key:` at the given indent, up to the next key at the same or a lower indent."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line == " " * indent + f"{key}:")
    out = []
    for line in lines[start + 1 :]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        out.append(line)
    return "\n".join(out)


def test_runs_nightly_and_on_demand() -> None:
    on = _block(CANARY, "on", 0)
    assert re.search(r'- cron: "\d{1,2} \d{1,2} \* \* \*"', on)
    assert "workflow_dispatch:" in on
    assert "drill:" in on and "extra-column" in on and "base_url:" in on


def test_targets_the_real_site_by_default() -> None:
    assert 'url="https://www.camara.leg.br/cotas"' in CANARY


def test_container_is_read_only_with_file_storage_under_runner_temp() -> None:
    assert "docker run --rm --read-only" in CANARY
    assert 'store="$RUNNER_TEMP/canary-store"' in CANARY
    assert '-v "$store:/canary-store"' in CANARY
    assert 'RAPADURA_STORAGE_URI="file:///canary-store"' in CANARY


def test_drill_server_listens_only_on_loopback() -> None:
    assert "http.server 8765 --bind 127.0.0.1" in CANARY


def test_issues_write_only_in_the_job() -> None:
    assert re.search(r"^permissions: \{\}$", CANARY, re.MULTILINE)
    assert CANARY.count("issues: write") == 1
    assert "issues: write" in _block(_block(CANARY, "jobs", 0), "canary", 2)


def test_no_secrets_and_no_persisted_credentials() -> None:
    assert "secrets." not in CANARY
    assert "persist-credentials: false" in CANARY
    assert "GITHUB_TOKEN: ${{ github.token }}" in CANARY


def test_inputs_reach_run_only_through_env() -> None:
    for line in CANARY.splitlines():
        if "${{ inputs." in line:
            assert re.match(r"^\s+[A-Z_]+: \$\{\{ inputs\.[a-z_]+ \}\}$", line), line


def test_actions_are_pinned_by_sha() -> None:
    for uses in re.findall(r"uses: (\S+)", CANARY):
        assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", uses), uses


def test_job_fails_after_the_alert_when_ingestion_failed() -> None:
    alert = CANARY.index("scripts/ci/canary_alert.py")
    fail = CANARY.index('if [ "${EXIT_CODE:-1}" != "0" ]')
    assert alert < fail


def test_osv_runs_on_every_pull_request_without_path_filter() -> None:
    on = _block(SECURITY, "on", 0)
    assert re.search(r"^  pull_request:$", on, re.MULTILINE)
    assert "paths" not in on
    assert "osv_gate.py" in _block(_block(SECURITY, "jobs", 0), "osv", 2)


def _ingestion_script() -> str:
    match = re.search(r"id: ingestion\n.*?run: \|\n(.*?)\n      - name:", CANARY, re.DOTALL)
    assert match
    return "\n".join(line.removeprefix(" " * 10) for line in match.group(1).splitlines())


@pytest.mark.parametrize("code", [0, 1])
def test_ingestion_exit_code_reaches_the_output(tmp_path: Path, code: int) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    line = '{"event": "schema_mismatch", "year": 2026}'
    stubs = {
        "docker": f"#!/bin/sh\necho '{line}'\nexit {code}\n",
        # Stand-in for coreutils timeout (absent on macOS): drop the duration and run the rest.
        "timeout": '#!/bin/sh\nshift\nexec "$@"\n',
    }
    for name, body in stubs.items():
        (bin_dir / name).write_text(body)
        (bin_dir / name).chmod(0o755)
    output = tmp_path / "github_output"
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "DRILL": "none",
        "BASE_URL": "",
        "RUNNER_TEMP": str(tmp_path),
        "GITHUB_OUTPUT": str(output),
    }
    result = subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", _ingestion_script()],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert f"exit-code={code}" in output.read_text().splitlines()
    assert (tmp_path / "canary.log").read_text().strip() == line
