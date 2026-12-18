"""Fail CI on high or critical OSV findings (CVSS >= 7.0, AD-12/AD-24, P0-008); report the rest.

Usage: python3 scripts/ci/osv_gate.py osv.json
Findings without a CVSS score fail too: an unscored vulnerability is not evidence of low severity.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

HIGH = 7.0


@dataclass(frozen=True)
class Finding:
    source: str
    package: str
    version: str
    ids: tuple[str, ...]
    score: float | None

    @property
    def blocking(self) -> bool:
        return self.score is None or self.score >= HIGH


def parse(report: dict) -> list[Finding]:
    findings = []
    for result in report.get("results", []):
        source = result.get("source", {}).get("path", "?")
        for package in result.get("packages", []):
            info = package.get("package", {})
            for group in package.get("groups", []):
                raw = group.get("max_severity") or ""
                findings.append(
                    Finding(
                        source=source,
                        package=info.get("name", "?"),
                        version=info.get("version", "?"),
                        ids=tuple(group.get("ids", [])),
                        score=float(raw) if raw else None,
                    )
                )
    return findings


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        sys.stderr.write("usage: osv_gate.py <osv-report.json>\n")
        return 2
    findings = parse(json.loads(Path(argv[1]).read_text()))
    for finding in sorted(findings, key=lambda f: -(f.score or 99)):
        level = "BLOCK" if finding.blocking else "warn "
        score = "unscored" if finding.score is None else f"{finding.score:.1f}"
        sys.stdout.write(
            f"{level} {finding.package}@{finding.version} {score} {','.join(finding.ids)} ({finding.source})\n"
        )
    blocking = [f for f in findings if f.blocking]
    sys.stdout.write(f"osv-gate: {len(blocking)} blocking, {len(findings) - len(blocking)} below CVSS {HIGH}\n")
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
