"""Write CEAP zips with one extra column, for the canary drill (P1-008) without the real site.

Usage: python3 scripts/ci/canary_fixture.py <out-dir> [--year <clock-year>]
Writes `Ano-<year>.csv.zip` for the clock year and the four before it, from `fixtures/ceap`. A year without its own
fixture reuses the newest one: the header check fails before any row is read. Stdlib only.
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "ceap"
EXTRA_COLUMN = "extraColumn"
BOM = "\ufeff"
YEARS_BEFORE = 4


def with_extra_column(text: str) -> str:
    """Same file with one more quoted column, keeping the BOM, the `;` separator and the LF line ends."""
    body = text.removeprefix(BOM)
    rows = list(csv.reader(io.StringIO(body, newline=""), delimiter=";"))
    out = io.StringIO(newline="")
    writer = csv.writer(out, delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\n")
    writer.writerow([*rows[0], EXTRA_COLUMN])
    writer.writerows([*row, ""] for row in rows[1:])
    return BOM + out.getvalue()


def source_fixture(year: int, fixtures: Path = FIXTURES) -> Path:
    own = fixtures / f"Ano-{year}.csv"
    return own if own.exists() else max(fixtures.glob("Ano-*.csv"))


def write_drill(out_dir: Path, clock_year: int, fixtures: Path = FIXTURES) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for year in range(clock_year - YEARS_BEFORE, clock_year + 1):
        text = with_extra_column(source_fixture(year, fixtures).read_text(encoding="utf-8"))
        path = out_dir / f"Ano-{year}.csv.zip"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            bundle.writestr(f"Ano-{year}.csv", text.encode("utf-8"))
        written.append(path)
    return written


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="canary_fixture.py")
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--year", type=int, default=None, help="clock year (default: current UTC year)")
    args = parser.parse_args(argv[1:])
    year = args.year if args.year is not None else datetime.now(UTC).year
    for path in write_drill(args.out_dir, year):
        sys.stdout.write(f"{path}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
