"""Integration gate: dbt build must run the unit and data tests offline."""

import json
import subprocess
from collections.abc import Callable
from pathlib import Path

import duckdb
import pytest
from rapadura_contracts.package import Package

from rapadura_intelligence import build

pytestmark = [pytest.mark.integration, pytest.mark.p0]


def test_build_from_empty_database(tmp_path: Path, collection: Callable[[str], Package]) -> None:
    package = collection("00000000190")
    database = tmp_path / "scratch.duckdb"
    assert not database.exists()
    try:
        build.rebuild(package, database)
    except subprocess.CalledProcessError as error:
        pytest.fail((error.stdout + error.stderr).decode())
    target = tmp_path / "target"
    manifest = json.loads((target / "manifest.json").read_bytes())
    nodes = manifest["nodes"]
    rule = nodes["model.rapadura_intelligence.rule_ceap_invalid_supplier_document"]
    assert rule["config"]["meta"] == {"rule_id": "ceap_invalid_supplier_document", "version": 1, "severity": "LOW"}
    results = json.loads((target / "run_results.json").read_bytes())["results"]
    passed = {result["unique_id"].split(".")[0] for result in results if result["status"] == "pass"}
    assert {"test", "unit_test"} <= passed
    assert any(
        result["unique_id"] == "test.rapadura_intelligence.indicio_id_vectors" and result["status"] == "pass"
        for result in results
    )
    with duckdb.connect(database, read_only=True) as db:
        assert {"stg_ceap__expenses", "int_ceap_expenses", rule["name"], "politicians", "indicios"} <= {
            row[0] for row in db.execute("show tables").fetchall()
        }
        assert db.execute("select count(*) from decisions").fetchone() == (0,)
        assert db.execute("select id from indicios").fetchall() == [
            ("df4d13381b82b69ad328f7d50b324cc4f35cbc6f23ef22cd4b5060118d175bb5",)
        ]
