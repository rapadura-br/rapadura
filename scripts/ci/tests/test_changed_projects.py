import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import changed_projects
from changed_projects import PROJECTS, SHARED, projects_for

ROOT = Path(__file__).resolve().parents[3]
ALL = set(PROJECTS)


@pytest.mark.parametrize(
    ("file", "expected"),
    [
        ("contracts/proto/rapadura/package/v1/manifest.proto", ALL),
        (".github/workflows/_python-service.yml", ALL),
        ("services/ingestion/src/x.py", {"ingestion", "intelligence", "web"}),
        ("services/intelligence/dbt/models/x.sql", {"intelligence", "web"}),
        ("services/web/app/root.tsx", {"web"}),
        ("fixtures/ceap/Ano-2026.csv", {"ingestion", "intelligence", "web"}),
        ("pnpm-lock.yaml", {"contracts", "web"}),
        ("docs/ci.md", set()),
        ("docs/justfile", set()),
        ("services/webhook/x.ts", set()),
    ],
)
def test_a_file_selects_the_projects_it_can_affect(file, expected):
    assert {project for project, run in projects_for(["README.md", file]).items() if run} == expected


def test_no_change_selects_nothing():
    assert not any(projects_for([]).values())


def test_every_listed_path_exists():
    for path in {*SHARED, *(path for paths in PROJECTS.values() for path in paths)}:
        assert (ROOT / path).exists(), path


def test_every_project_is_behind_the_gate():
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    needs = re.search(r"^  ci:\n    needs: \[(.+)\]$", workflow, re.MULTILINE)
    assert needs is not None
    assert set(needs[1].split(", ")) == {"changes", *PROJECTS}
    for project in PROJECTS:
        assert f"uses: ./.github/workflows/{project}.yml" in workflow


@pytest.mark.parametrize("base", ["", "0" * 40, "not-a-commit"])
def test_an_unknown_base_tests_everything(monkeypatch, capsys, base):
    monkeypatch.setattr(sys, "argv", ["changed_projects.py", base])
    monkeypatch.chdir(ROOT)
    assert changed_projects.main() == 0
    assert capsys.readouterr().out.splitlines() == [f"{project}=true" for project in PROJECTS]


def test_a_moved_file_counts_in_its_old_folder(tmp_path, monkeypatch):
    def git(*args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.test", "-c", "commit.gpgsign=false", *args],
            cwd=tmp_path, check=True, capture_output=True,
        )

    git("init", "-b", "main")
    (tmp_path / "services/web").mkdir(parents=True)
    (tmp_path / "services/web/a.txt").write_text("same content\n")
    git("add", "-A")
    git("commit", "-m", "one")
    git("checkout", "-b", "topic")
    (tmp_path / "docs").mkdir()
    git("mv", "services/web/a.txt", "docs/a.txt")
    git("commit", "-m", "two")
    monkeypatch.chdir(tmp_path)
    assert sorted(changed_projects.changed_files("main")) == ["docs/a.txt", "services/web/a.txt"]


SKIPPED = {"result": "skipped", "outputs": {}}


@pytest.mark.parametrize(
    ("web", "selected", "changes", "passes"),
    [
        ("success", "true", "success", True),
        ("skipped", "false", "success", True),
        ("skipped", "true", "success", False),
        ("failure", "true", "success", False),
        ("cancelled", "true", "success", False),
        ("skipped", "", "failure", False),
    ],
)
def test_the_gate_fails_closed(web, selected, changes, passes):
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    program = re.search(r"jq -e '(.+?)'$", workflow, re.MULTILINE | re.DOTALL)[1]
    outputs = {**dict.fromkeys(PROJECTS, "false"), "web": selected}
    needs = {
        "changes": {"result": changes, "outputs": outputs},
        **dict.fromkeys(PROJECTS, SKIPPED),
        "web": {"result": web, "outputs": {}},
    }
    result = subprocess.run(["jq", "-e", program], input=json.dumps(needs), capture_output=True, text=True)
    assert (result.returncode == 0) is passes, result.stderr
