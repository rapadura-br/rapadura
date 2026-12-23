"""canary_fixture.py: the drill zips carry the extra column and the BOM (P1-008 drill)."""

import csv
import io
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import canary_fixture


def _csv(path: Path) -> str:
    with zipfile.ZipFile(path) as bundle:
        names = bundle.namelist()
        assert len(names) == 1 and names[0].endswith(".csv")
        return bundle.read(names[0]).decode("utf-8")


def test_writes_clock_year_and_four_before(tmp_path: Path) -> None:
    paths = canary_fixture.write_drill(tmp_path, 2027)
    assert [p.name for p in paths] == [f"Ano-{y}.csv.zip" for y in range(2023, 2028)]


def test_zip_has_extra_column_and_bom(tmp_path: Path) -> None:
    text = _csv(canary_fixture.write_drill(tmp_path, 2026)[-1])
    assert text.startswith("\ufeff")
    rows = list(csv.reader(io.StringIO(text.removeprefix("\ufeff"), newline=""), delimiter=";"))
    original = (canary_fixture.FIXTURES / "Ano-2026.csv").read_text(encoding="utf-8").removeprefix("\ufeff")
    source = list(csv.reader(io.StringIO(original, newline=""), delimiter=";"))
    assert rows[0] == [*source[0], "extraColumn"]
    assert rows[1:] == [[*row, ""] for row in source[1:]]


def test_every_field_stays_quoted(tmp_path: Path) -> None:
    text = _csv(canary_fixture.write_drill(tmp_path, 2026)[-1])
    header = text.removeprefix("\ufeff").split("\n", 1)[0]
    assert header.startswith('"txNomeParlamentar";') and header.endswith(';"extraColumn"')
    assert "\r" not in text


def test_year_without_fixture_reuses_newest(tmp_path: Path) -> None:
    assert canary_fixture.source_fixture(2030) == canary_fixture.FIXTURES / "Ano-2026.csv"
    assert canary_fixture.source_fixture(2024) == canary_fixture.FIXTURES / "Ano-2024.csv"


def test_main_takes_year_argument(tmp_path: Path) -> None:
    assert canary_fixture.main(["canary_fixture.py", str(tmp_path / "out"), "--year", "2026"]) == 0
    assert max(p.name for p in (tmp_path / "out").iterdir()) == "Ano-2026.csv.zip"
