import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import osv_gate


def _report(*severities: str) -> dict:
    groups = [{"ids": [f"GHSA-{i}"], "max_severity": s} for i, s in enumerate(severities)]
    return {"results": [{"source": {"path": "pnpm-lock.yaml"}, "packages": [{"package": {"name": "p", "version": "1"}, "groups": groups}]}]}


def _run(tmp_path: Path, report: dict) -> int:
    path = tmp_path / "osv.json"
    path.write_text(json.dumps(report))
    return osv_gate.main(["osv_gate.py", str(path)])


def test_no_findings_passes(tmp_path: Path) -> None:
    assert _run(tmp_path, {"results": []}) == 0


def test_medium_and_low_only_pass(tmp_path: Path) -> None:
    assert _run(tmp_path, _report("6.9", "3.1")) == 0


def test_high_blocks(tmp_path: Path) -> None:
    assert _run(tmp_path, _report("7.0")) == 1


def test_critical_blocks(tmp_path: Path) -> None:
    assert _run(tmp_path, _report("9.8", "2.0")) == 1


def test_unscored_blocks(tmp_path: Path) -> None:
    assert _run(tmp_path, _report("")) == 1


def test_bad_usage_is_an_error_not_a_pass() -> None:
    assert osv_gate.main(["osv_gate.py"]) == 2
