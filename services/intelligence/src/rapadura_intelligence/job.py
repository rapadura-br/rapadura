"""One collection to one publication, with no persistent database."""

import json
import os
import re
import secrets
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import duckdb
from rapadura_contracts.package import (
    Package,
    PackageIntegrityError,
    PackageNotFoundError,
    PackageWriter,
    new_run_id,
    read_latest,
    utc_timestamp,
)
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import Storage, storage_from_uri

from rapadura_intelligence import __version__, build

RUN_ID = re.compile(r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{4}")
PUBLICATION = {
    "politicians": "rapadura.publication.v1.Politician",
    "indicios": "rapadura.publication.v1.Indicio",
}


def _already_published(storage: Storage, collection: Package) -> bool:
    try:
        previous = read_latest(storage, "intelligence", "publication", required_messages=tuple(PUBLICATION.values()))
    except PackageNotFoundError:
        return False

    if previous.manifest.get("producerVersion") != __version__:
        # New code may give other Indícios from the same collection: publish again.
        return False
    match previous.manifest["inputs"]:
        case [{"producer": "ingestion", "dataset": "collections_ceap", "runId": run, "manifestSha256": digest}] if (
            isinstance(run, str)
            and isinstance(digest, str)
            and RUN_ID.fullmatch(run)
            and re.fullmatch(r"[0-9a-f]{64}", digest)
        ):
            if run != collection.run_id:
                return False
            if digest != collection.manifest_sha256:
                raise PackageIntegrityError("collection manifest changed for a published run")
            return True
        case _:
            raise PackageIntegrityError("invalid publication inputs")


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
        collection = read_latest(
            storage, "ingestion", "collections_ceap", required_messages=(build.EXPENSE, build.SOURCE_FILE)
        )
        if not RUN_ID.fullmatch(collection.run_id):
            raise PackageIntegrityError("invalid collection run id")
        stage = "read_publication"
        if _already_published(storage, collection):
            emit("run_finished", unchanged=True, duration_ms=round((monotonic() - start) * 1000))
            return 0
        writer = PackageWriter(
            storage, "intelligence", "publication", __version__, run_id, started_at, inputs=(collection,)
        )
        stage = "build"
        with TemporaryDirectory(prefix="rapadura-") as directory:
            database = Path(directory) / "scratch.duckdb"
            build.rebuild(collection, database)
            stage = "publish"
            with duckdb.connect(database, read_only=True) as db:
                for model, name in PUBLICATION.items():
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
