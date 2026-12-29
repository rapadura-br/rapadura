"""Which projects a change must test, as GitHub Actions outputs (`contracts=true`). Used by .github/workflows/ci.yml.

usage: changed_projects.py <base commit>   (no usable base: every project is tested)
"""

import subprocess
import sys

# Any change here can affect every project.
SHARED = (
    ".github/workflows/ci.yml",
    ".github/workflows/_node-package.yml",
    ".github/workflows/_python-service.yml",
    "contracts/",  # every consumer runs when a contract changes (B-4, R-013)
    "infra/compose.test.yaml",
    "justfile",
    "scripts/ci/changed_projects.py",
)
# A folder ends with `/`; anything else is one file.
PROJECTS = {
    "contracts": (".github/workflows/contracts.yml", "pnpm-lock.yaml", "pnpm-workspace.yaml", "biome.json"),
    "ingestion": (".github/workflows/ingestion.yml", "fixtures/ceap/", "services/ingestion/"),
    "intelligence": (
        ".github/workflows/intelligence.yml",
        "fixtures/ceap/",
        "services/ingestion/",
        "services/intelligence/",
    ),
    "web": (
        ".github/workflows/web.yml",
        "biome.json",
        "fixtures/ceap/",
        "package.json",
        "pnpm-lock.yaml",
        "pnpm-workspace.yaml",
        "scripts/ci/junit_reconcile.py",
        # The end-to-end spec runs the three services (AD-24).
        "services/ingestion/",
        "services/intelligence/",
        "services/web/",
    ),
}


def projects_for(files: list[str]) -> dict[str, bool]:
    def touched(paths: tuple[str, ...]) -> bool:
        return any(file == path or (path.endswith("/") and file.startswith(path)) for file in files for path in paths)

    return {project: touched(SHARED + paths) for project, paths in PROJECTS.items()}


def changed_files(base: str) -> list[str] | None:
    """Files that differ from the merge base with `base`, both names of a rename. None when git cannot tell."""
    result = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", "-z", f"{base}...HEAD"], capture_output=True, text=True
    )
    return result.stdout.split("\0")[:-1] if result.returncode == 0 else None


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else ""
    files = changed_files(base) if base else None
    selected = dict.fromkeys(PROJECTS, True) if files is None else projects_for(files)
    for project, run in selected.items():
        print(f"{project}={str(run).lower()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
