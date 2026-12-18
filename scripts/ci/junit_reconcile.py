"""Fail when a JUnit report holds fewer test cases than the runner discovered.

A suite that silently stopped running most of itself must fail, not pass faster (ci-burn-in.md).
Usage: python3 scripts/ci/junit_reconcile.py <junit.xml> <discovered-count>
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET  # noqa: S405 - parses our own CI report, not untrusted input


def count_cases(path: str) -> int:
    return sum(1 for _ in ET.parse(path).getroot().iter("testcase"))  # noqa: S314


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        sys.stderr.write("usage: junit_reconcile.py <junit.xml> <discovered-count>\n")
        return 2
    executed, discovered = count_cases(argv[1]), int(argv[2])
    sys.stdout.write(f"junit-reconcile: {executed} reported / {discovered} discovered\n")
    return 0 if executed >= discovered else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
