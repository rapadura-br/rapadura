"""renovate.json: release files ignored and every dependency source covered (E04-REQ-05, E04-REQ-06)."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CONFIG = json.loads((ROOT / "renovate.json").read_text())


def test_release_files_ignored() -> None:
    ignored = set(CONFIG["ignorePaths"])
    assert {"**/CHANGELOG.md", "**/version.txt", ".release-please-manifest.json"} <= ignored


def test_managers_cover_lockfiles_images_and_actions() -> None:
    # pep621 reads uv.lock, npm reads pnpm-lock.yaml; the regex manager covers `docker run` images.
    assert {"pep621", "npm", "dockerfile", "docker-compose", "github-actions", "custom.regex"} <= set(
        CONFIG["enabledManagers"]
    )
    assert "config:recommended" in CONFIG["extends"]
    assert "helpers:pinGitHubActionDigests" in CONFIG["extends"]
    assert CONFIG["lockFileMaintenance"]["enabled"] is True


def _workflow_images() -> set[tuple[str, str]]:
    (manager,) = CONFIG["customManagers"]
    # Renovate uses `(?<name>)`; Python spells named groups `(?P<name>)`.
    pattern = re.compile(manager["matchStrings"][0].replace("(?<", "(?P<"))
    found = set()
    for path in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        found |= {(m["depName"], m["currentValue"]) for m in pattern.finditer(path.read_text())}
    return found


def test_docker_run_images_in_workflows_are_found() -> None:
    images = {name for name, _ in _workflow_images()}
    assert {
        "ghcr.io/gitleaks/gitleaks",
        "ghcr.io/google/osv-scanner",
        "bufbuild/buf",
        "ghcr.io/renovatebot/renovate",
    } <= images


def test_project_images_are_not_mistaken_for_dependencies() -> None:
    assert not any(name.startswith("ghcr.io/rapadura-br/") for name, _ in _workflow_images())


def test_runtime_updates_are_fix_commits_so_they_get_released() -> None:
    rules = CONFIG["packageRules"]
    assert {
        "matchManagers": ["pep621"],
        "matchDepTypes": ["project.dependencies"],
        "semanticCommitType": "fix",
    }.items() <= next(r for r in rules if r["matchManagers"] == ["pep621"]).items()
    dockerfile = next(r for r in rules if r["matchManagers"] == ["dockerfile"])
    assert dockerfile["semanticCommitType"] == "fix"
    assert "matchDepTypes" not in dockerfile


def test_minimum_release_age_matches_pnpm() -> None:
    assert CONFIG["minimumReleaseAge"] == "3 days"
