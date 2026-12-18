import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import junit_reconcile

JUNIT = """<testsuites><testsuite name="s">{cases}</testsuite></testsuites>"""


def _write(tmp_path: Path, cases: int) -> str:
    path = tmp_path / "junit.xml"
    path.write_text(JUNIT.format(cases="".join(f'<testcase name="t{i}"/>' for i in range(cases))))
    return str(path)


def test_all_discovered_tests_reported_passes(tmp_path: Path) -> None:
    assert junit_reconcile.main(["r", _write(tmp_path, 3), "3"]) == 0


def test_missing_tests_fail(tmp_path: Path) -> None:
    assert junit_reconcile.main(["r", _write(tmp_path, 1), "3"]) == 1


def test_skipped_cases_still_count_as_reported(tmp_path: Path) -> None:
    path = tmp_path / "junit.xml"
    path.write_text(JUNIT.format(cases='<testcase name="a"><skipped/></testcase>'))
    assert junit_reconcile.main(["r", str(path), "1"]) == 0
