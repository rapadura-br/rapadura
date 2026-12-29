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
import pyarrow as pa  # type: ignore[import-untyped]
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
UTC_INSTANT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?Z")
PUBLICATION = {
    "politicians": "rapadura.publication.v1.Politician",
    "indicios": "rapadura.publication.v1.Indicio",
}


def _check_run_id(run_id: str) -> None:
    if not RUN_ID.fullmatch(run_id):
        raise PackageIntegrityError("invalid run id")
    datetime.strptime(run_id[:16], "%Y%m%dT%H%M%SZ")


def _read_reviews(storage: Storage) -> Package | None:
    try:
        package = read_latest(storage, "web", "review_decisions", required_messages=(build.REVIEW_DECISION,))
    except PackageNotFoundError:
        # Only the first publication without a prior review input may omit this source.
        return None
    _check_run_id(package.run_id)
    version = package.manifest["producerVersion"]
    if not isinstance(version, str) or not version.strip():
        raise PackageIntegrityError("missing review producer version")
    for field in ("startedAt", "finishedAt"):
        instant = package.manifest[field]
        if not isinstance(instant, str) or not UTC_INSTANT.fullmatch(instant):
            raise PackageIntegrityError(f"invalid review {field}")
        datetime.fromisoformat(instant)
    if package.manifest["inputs"] or len(package.files) != 1:
        raise PackageIntegrityError("invalid review snapshot")
    return package


def _read_links(storage: Storage) -> dict[str, Package]:
    """The packages that connect people, once the ingestion writes them. Without one, its rules find nothing."""
    packages: dict[str, Package] = {}
    for dataset, messages in build.LINK_INPUTS.items():
        try:
            package = read_latest(storage, "ingestion", dataset, required_messages=tuple(messages))
        except PackageNotFoundError:
            continue
        _check_run_id(package.run_id)
        packages[dataset] = package
    return packages


def _already_published(storage: Storage, inputs: tuple[Package, ...]) -> bool:
    try:
        previous = read_latest(storage, "intelligence", "publication", required_messages=tuple(PUBLICATION.values()))
    except PackageNotFoundError:
        return False

    _check_run_id(previous.run_id)
    recorded = previous.manifest["inputs"]
    if not isinstance(recorded, list):
        raise PackageIntegrityError("invalid publication inputs")

    # Check every prior input, even on a new release or when another input changed.
    remaining = {(package.manifest["producer"], package.manifest["dataset"]): package for package in inputs}
    unchanged = previous.manifest["producerVersion"] == __version__
    for entry in recorded:
        package = remaining.pop((entry["producer"], entry["dataset"]), None)
        if package is None:
            raise PackageIntegrityError("missing, duplicate or unknown publication input")
        _check_run_id(entry["runId"])
        digest = entry["manifestSha256"]
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise PackageIntegrityError("invalid input manifest hash")
        if entry["runId"] != package.run_id:
            unchanged = False
        elif digest != package.manifest_sha256:
            raise PackageIntegrityError("input manifest changed for a published run")

    if ("ingestion", "collections_ceap") in remaining:
        raise PackageIntegrityError("publication lacks a collection")
    # A first snapshot, even with zero decisions, changes the lineage.
    return unchanged and not remaining


def _fit(table: pa.Table, schema: pa.Schema) -> pa.Table:
    """The table in the types of the contract. Arrow refuses to cast an absent struct whose own fields are required, so
    those columns are built again; tests/links.sql checks what is required inside them."""
    columns = [
        pa.chunked_array([table.column(field.name).combine_chunks().to_pylist()], type=field.type)
        if pa.types.is_struct(field.type)
        else table.select([field.name]).cast(pa.schema([field])).column(0)
        for field in schema
    ]
    return pa.table(columns, schema=schema)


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
        _check_run_id(collection.run_id)
        stage = "read_reviews"
        reviews = _read_reviews(storage)
        stage = "read_links"
        links = _read_links(storage)
        inputs = (collection, *links.values(), *(() if reviews is None else (reviews,)))
        stage = "read_publication"
        if _already_published(storage, inputs):
            emit("run_finished", unchanged=True, duration_ms=round((monotonic() - start) * 1000))
            return 0
        writer = PackageWriter(storage, "intelligence", "publication", __version__, run_id, started_at, inputs=inputs)
        stage = "build"
        with TemporaryDirectory(prefix="rapadura-") as directory:
            database = Path(directory) / "scratch.duckdb"
            build.rebuild(collection, database, reviews, links)
            stage = "publish"
            with duckdb.connect(database, read_only=True) as db:
                for model, name in PUBLICATION.items():
                    writer.write_table(name, _fit(db.table(model).to_arrow_table(), arrow_schema(name)))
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
