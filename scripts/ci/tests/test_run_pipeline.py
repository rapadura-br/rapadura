"""`just run-pipeline`: the order of the jobs, the stop at the first failure and the shared storage root (E04-REQ-09/10)."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
INGESTION = "-m rapadura_ingestion"
INTELLIGENCE = "-m rapadura_intelligence"
LOAD = "scripts/load-publication.ts"
EXPORT = "scripts/export-decisions.ts"

# Stands for `uv` and `node`: writes down each call, and fails the job named in FAIL.
FAKE_TOOL = """#!/bin/sh
echo "$RAPADURA_STORAGE_URI $*" >> "$CALLS"
case "$*" in *"${FAIL:-no job}"*) exit 1 ;; esac
"""


@pytest.fixture
def run(tmp_path):
    just = shutil.which("just")
    assert just, "just is required"
    tools = tmp_path / "bin"
    tools.mkdir()
    for name in ("uv", "node"):
        (tools / name).write_text(FAKE_TOOL)
        (tools / name).chmod(0o755)
    calls = tmp_path / "calls"

    def run_pipeline(**settings):
        env = {
            "PATH": f"{tools}:{Path(just).parent}:/usr/bin:/bin",
            "HOME": str(tmp_path),
            "CALLS": str(calls),
            "RAPADURA_STORAGE_URI": "file:///storage",
            "RAPADURA_DATABASE_JOBS_URL": "postgres://unused",
            **settings,
        }
        # `--no-deps`: the contracts need Node, and no job really runs.
        result = subprocess.run([just, "--no-deps", "run-pipeline"], cwd=ROOT, env=env, capture_output=True, text=True)
        return result, calls.read_text().splitlines() if calls.exists() else []

    return run_pipeline


def jobs(calls):
    known = (INGESTION, INTELLIGENCE, LOAD, EXPORT)
    return [next(job for job in known if job in call) for call in calls]


def test_runs_every_job_in_order(run):
    result, calls = run()
    assert result.returncode == 0, result.stderr
    assert jobs(calls) == [INGESTION, INTELLIGENCE, LOAD, EXPORT]


@pytest.mark.parametrize(
    ("failing", "ran"),
    [
        (INGESTION, [INGESTION]),
        (INTELLIGENCE, [INGESTION, INTELLIGENCE]),
        (LOAD, [INGESTION, INTELLIGENCE, LOAD]),
        (EXPORT, [INGESTION, INTELLIGENCE, LOAD, EXPORT]),
    ],
)
def test_stops_at_first_failure(run, failing, ran):
    result, calls = run(FAIL=failing)
    assert result.returncode == 1
    assert jobs(calls) == ran


@pytest.mark.parametrize(
    ("configured", "expected"),
    [
        ("file://./.data", f"file://{ROOT}/.data"),
        ("file:///srv/rapadura", "file:///srv/rapadura"),
        ("s3://bucket/prefix", "s3://bucket/prefix"),
    ],
)
def test_every_job_gets_the_same_storage_root(run, configured, expected):
    _, calls = run(RAPADURA_STORAGE_URI=configured)
    assert [call.split(" ", 1)[0] for call in calls] == [expected] * 4


@pytest.mark.parametrize("name", ["RAPADURA_STORAGE_URI", "RAPADURA_DATABASE_JOBS_URL"])
def test_missing_configuration_stops_before_the_first_job(run, name):
    result, calls = run(**{name: ""})
    assert result.returncode == 1
    assert name in result.stderr
    assert calls == []


def test_the_fixture_site_answers_any_year_and_returns_the_exit_code():
    program = (
        "import os, sys, urllib.request as u; b = os.environ['RAPADURA_CEAP_BASE_URL'];"
        "sizes = [len(u.urlopen(f'{b}/Ano-{y}.csv.zip').read()) for y in (2023, 2031)];"
        "sys.exit(7 if all(sizes) else 1)"
    )
    command = [sys.executable, str(ROOT / "fixtures/ceap/with_site.py"), sys.executable, "-c", program]
    assert subprocess.run(command, env={**os.environ, "NO_PROXY": "127.0.0.1"}).returncode == 7
