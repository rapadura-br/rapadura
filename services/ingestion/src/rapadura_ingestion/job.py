"""Ingestion job wiring (E01 story 1): fetch -> raw -> parse -> `collections_ceap` package.

Clock, fetch and storage are injected so tests run against `fixtures/ceap/` without the network (R-021).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import datetime

import pyarrow as pa
from rapadura_contracts.package import (
    Package,
    PackageNotFoundError,
    PackageWriter,
    put_raw_if_absent,
    raw_key,
    read_latest,
    utc_timestamp,
)
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import Storage
from structlog.typing import FilteringBoundLogger

from rapadura_ingestion import __version__
from rapadura_ingestion.fetch import extract_csv
from rapadura_ingestion.settings import Settings
from rapadura_ingestion.sources.ceap import EXPENSE_MESSAGE, SOURCE_FILE_MESSAGE, parse_expenses

PRODUCER = "ingestion"
DATASET = "collections_ceap"
SOURCE = "ceap"

Fetch = Callable[[str], bytes]


def collection_years(now: datetime, count: int) -> list[int]:
    """The clock year and the `count - 1` before it, oldest first."""
    return list(range(now.year - count + 1, now.year + 1))


def source_url(base_url: str, year: int) -> str:
    return f"{base_url.rstrip('/')}/Ano-{year}.csv.zip"


def _first_seen_by_raw_key(storage: Storage) -> dict[str, str]:
    try:
        latest = read_latest(storage, PRODUCER, DATASET)
    except PackageNotFoundError:
        return {}
    table = latest.read_table(SOURCE_FILE_MESSAGE)
    keys = table.column("raw_key").to_pylist()
    runs = table.column("first_seen_run_id").to_pylist()
    return {str(key): str(run) for key, run in zip(keys, runs, strict=True)}


def run(
    *,
    settings: Settings,
    storage: Storage,
    clock: Callable[[], datetime],
    run_id: str,
    started_at: datetime,
    fetch: Fetch,
    log: FilteringBoundLogger,
) -> Package:
    """Collect the last `ceap_years` CEAP files and write one package run."""
    known_first_seen = _first_seen_by_raw_key(storage)
    expense_schema = arrow_schema(EXPENSE_MESSAGE)
    expense_tables: list[pa.Table] = []
    source_rows: list[dict[str, object]] = []

    for year in collection_years(started_at, settings.ceap_years):
        url = source_url(settings.ceap_base_url, year)
        archive = fetch(url)
        fetched_at = clock()
        data = extract_csv(archive)
        sha256 = hashlib.sha256(data).hexdigest()
        key = raw_key(SOURCE, sha256, "csv")
        log.info("source_fetched", year=year, url=url, size_bytes=len(data), sha256=sha256)

        # Raw first: a file that fails to parse is the evidence needed to study the format change (AD-28).
        written = put_raw_if_absent(storage, SOURCE, sha256, "csv", data)
        log.info("raw_stored" if written else "raw_already_present", year=year, raw_key=key)
        parsed = parse_expenses(data, key)
        log.info("source_parsed", year=year, rows=parsed.row_count)

        expense_tables.append(pa.Table.from_pydict(parsed.columns, schema=expense_schema))
        source_rows.append(
            {
                "year": year,
                "source_url": url,
                "raw_key": key,
                "sha256": sha256,
                "size_bytes": len(data),
                "row_count": parsed.row_count,
                "fetched_at": utc_timestamp(fetched_at),
                # A key without a recorded run (e.g. an earlier run failed after the raw put) starts at this run.
                "first_seen_run_id": known_first_seen.get(key, run_id),
            }
        )

    writer = PackageWriter(
        storage=storage,
        producer=PRODUCER,
        dataset=DATASET,
        producer_version=__version__,
        run_id=run_id,
        started_at=started_at,
    )
    writer.write_table(EXPENSE_MESSAGE, pa.concat_tables(expense_tables))
    writer.write_table(SOURCE_FILE_MESSAGE, pa.Table.from_pylist(source_rows, schema=arrow_schema(SOURCE_FILE_MESSAGE)))
    package = writer.commit(finished_at=clock())
    log.info(
        "package_written",
        dataset=DATASET,
        files=[entry.path for entry in package.files],
        rows={entry.path: entry.row_count for entry in package.files},
    )
    return package
