"""The dbt project compiles and keeps the AD-20 layout; Regras and the Indício id macro test on top of it (E02)."""

from pathlib import Path

import pytest
from dbt.cli.main import dbtRunner

pytestmark = pytest.mark.unit

DBT_DIR = Path(__file__).resolve().parents[2] / "dbt"


def test_dbt_project_parses(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAPADURA_DBT_DUCKDB_PATH", str(tmp_path / "scratch.duckdb"))
    monkeypatch.setenv("DBT_SEND_ANONYMOUS_USAGE_STATS", "false")
    monkeypatch.setenv("DBT_LOG_PATH", str(tmp_path / "logs"))
    result = dbtRunner().invoke(
        ["parse", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR), "--target-path", str(tmp_path)]
    )
    assert result.success, result.exception


@pytest.mark.parametrize("folder", ["trusted/staging", "trusted/intermediate", "rules", "refined"])
def test_model_folders_follow_ad20(folder: str) -> None:
    assert (DBT_DIR / "models" / folder).is_dir()
