"""Generator of `contracts/testdata/packages/`, the packages both protocol libraries read (AD-15, R-003, P0-001).

`uv run python -m rapadura_testing.sample_packages <dir>` rewrites the five cases and `expected.json`. The samples
are committed: Parquet bytes may change with the pyarrow version, so regenerate only when a case changes.
"""

from __future__ import annotations

import io
import json
import shutil
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from rapadura_contracts.package import LATEST_FILE, MANIFEST_FILE, Package, PackageWriter, new_run_id
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import FileStorage

PRODUCER = "ingestion"
DATASET = "collections_ceap"
MESSAGE = "rapadura.collections_ceap.v1.SourceFile"

OLDER = (datetime(2026, 12, 18, 3, tzinfo=UTC), "a1b2")
NEWER = (datetime(2026, 12, 19, 3, tzinfo=UTC), "c3d4")


def _table(run_id: str, started_at: datetime, rows: int, source_rows: int = 7) -> pa.Table:
    """Fictitious rows: the samples exercise the protocol, not the CEAP."""
    return pa.Table.from_pylist(
        [
            {
                "year": 2023 + i,
                "source_url": f"https://example.org/Ano-{2023 + i}.csv.zip",
                "raw_key": f"rapadura-raw/ceap/{i:064x}.csv",
                "sha256": f"{i:064x}",
                "size_bytes": 100 + i,
                "row_count": source_rows,
                "fetched_at": f"{started_at:%Y-%m-%dT%H:%M:%SZ}",
                "first_seen_run_id": run_id,
                "content_sha256": f"{i:064x}",
            }
            for i in range(rows)
        ],
        schema=arrow_schema(MESSAGE),
    )


def _write_run(storage: FileStorage, moment: tuple[datetime, str], rows: int) -> Package:
    started_at, suffix = moment
    run_id = new_run_id(lambda: started_at, lambda _size: suffix)
    writer = PackageWriter(
        storage=storage,
        producer=PRODUCER,
        dataset=DATASET,
        producer_version="0.1.0",
        run_id=run_id,
        started_at=started_at,
    )
    writer.write_table(MESSAGE, _table(run_id, started_at, rows))
    return writer.commit(finished_at=started_at + timedelta(minutes=5))


def build(target: Path) -> None:
    """Write every case below `target`, replacing the earlier ones."""
    expected: dict[str, dict[str, str]] = {}

    def start(case: str) -> tuple[FileStorage, Package]:
        shutil.rmtree(target / case, ignore_errors=True)
        storage = FileStorage(target / case)
        return storage, _write_run(storage, OLDER, rows=2)

    def resolves(case: str, package: Package) -> None:
        expected[case] = {"runId": package.run_id, "manifestSha256": package.manifest_sha256}

    storage, _ = start("valid")
    resolves("valid", _write_run(storage, NEWER, rows=3))

    # A producer that died after the Parquet file: the newer folder has no manifest.
    storage, older = start("run-without-manifest")
    newer = _write_run(storage, NEWER, rows=3)
    (storage.root / newer.prefix / newer.run_id / MANIFEST_FILE).unlink()
    storage.write(f"{newer.prefix}/{LATEST_FILE}", older.run_id.encode("ascii"))
    resolves("run-without-manifest", older)

    # A producer that died between the manifest and `_LATEST`.
    storage, older = start("failed-before-latest")
    newer = _write_run(storage, NEWER, rows=3)
    storage.write(f"{newer.prefix}/{LATEST_FILE}", older.run_id.encode("ascii"))
    resolves("failed-before-latest", older)

    # Readable Parquet with the size and the rows the manifest lists: only the hash tells it is another file.
    storage, _ = start("bad-hash")
    newer = _write_run(storage, NEWER, rows=3)
    buffer = io.BytesIO()
    pq.write_table(_table(newer.run_id, NEWER[0], rows=3, source_rows=8), buffer)
    if len(buffer.getvalue()) != newer.files[0].size_bytes:
        raise RuntimeError("the bad-hash sample must keep the size of the original file")
    storage.write(f"{newer.prefix}/{newer.run_id}/{newer.files[0].path}", buffer.getvalue())
    expected["bad-hash"] = {"error": "integrity"}

    storage, _ = start("latest-without-manifest")
    newer = _write_run(storage, NEWER, rows=3)
    (storage.root / newer.prefix / newer.run_id / MANIFEST_FILE).unlink()
    expected["latest-without-manifest"] = {"error": "integrity"}

    (target / "expected.json").write_text(json.dumps(expected, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
