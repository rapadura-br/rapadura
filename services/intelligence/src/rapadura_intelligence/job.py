"""One collection to one publication, with no persistent database."""

import json
import os
import secrets
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import duckdb
from rapadura_contracts.package import PackageWriter, new_run_id, read_latest, utc_timestamp
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import storage_from_uri

from rapadura_intelligence import __version__, build


def _now() -> datetime:
    return datetime.now(UTC)


def _hex(size: int) -> str:
    return secrets.token_hex((size + 1) // 2)[:size]


def main(*, clock: Callable[[], datetime] = _now, hex_source: Callable[[int], str] = _hex) -> int:
    start = monotonic()
    started_at = clock()
    run_id = new_run_id(lambda: started_at, hex_source)

    def emit(event: str, level: str = "info", **fields: object) -> None:
        data = {
            "ts": utc_timestamp(clock()),
            "level": level,
            "service": "intelligence",
            "run_id": run_id,
            "event": event,
            **fields,
        }
        sys.stdout.write(json.dumps(data) + "\n")
        sys.stdout.flush()

    emit("run_started")
    stage = "read_collection"
    try:
        storage = storage_from_uri(os.environ["RAPADURA_STORAGE_URI"])
        collection = read_latest(storage, "ingestion", "collections_ceap")
        writer = PackageWriter(
            storage, "intelligence", "publication", __version__, run_id, started_at, inputs=(collection,)
        )
        stage = "build"
        with TemporaryDirectory(prefix="rapadura-") as directory:
            database = Path(directory) / "scratch.duckdb"
            build.rebuild(collection, database)
            stage = "publish"
            with duckdb.connect(database, read_only=True) as db:
                for model, message in (("politicians", "Politician"), ("indicios", "Indicio")):
                    name = f"rapadura.publication.v1.{message}"
                    table = db.table(model).to_arrow_table().cast(arrow_schema(name))
                    writer.write_table(name, table)
        writer.commit(finished_at=clock())
    except Exception as error:
        # Never log exception messages: dbt and Arrow may include supplier data in them.
        emit(
            "run_failed",
            "error",
            stage=stage,
            error=type(error).__name__,
            duration_ms=round((monotonic() - start) * 1000),
        )
        return 1
    emit("run_finished", duration_ms=round((monotonic() - start) * 1000))
    return 0
