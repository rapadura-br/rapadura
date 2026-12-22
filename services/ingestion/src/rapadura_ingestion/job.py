"""Ingestion job wiring (E01): fetch -> raw -> compare with the last package -> parse -> `collections_ceap` package.

Clock, fetch and storage are injected so tests run against `fixtures/ceap/` without the network (R-021).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime

import pyarrow as pa
from rapadura_contracts.package import (
    Package,
    PackageIntegrityError,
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
from rapadura_ingestion.fetch import DownloadError, extract_csv
from rapadura_ingestion.logging import NOTHING_CHANGED, PACKAGE_WRITTEN, YEAR_NOT_PUBLISHED
from rapadura_ingestion.settings import Settings
from rapadura_ingestion.sources.ceap import (
    EXPENSE_MESSAGE,
    SOURCE_FILE_MESSAGE,
    SchemaMismatch,
    content_sha256,
    parse_expenses,
)

PRODUCER = "ingestion"
DATASET = "collections_ceap"
SOURCE = "ceap"

# AD-31: until this month the clock year may still be unpublished; later, a 404 means something broke.
LAST_MONTH_WITHOUT_CLOCK_YEAR = 3

Fetch = Callable[[str], bytes]
Logger = FilteringBoundLogger


class RawIntegrityError(RuntimeError):
    """A raw object no longer has the bytes its key names."""


@dataclass(frozen=True, slots=True)
class FetchedFile:
    """One source file already in raw. The bytes stay there: a parsed year alone takes close to 1 GB of memory."""

    year: int
    url: str
    raw_key: str
    sha256: str
    content_sha256: str
    size_bytes: int
    fetched_at: datetime


def collection_years(last_year: int, count: int) -> list[int]:
    """`last_year` and the `count - 1` before it, oldest first."""
    return list(range(last_year - count + 1, last_year + 1))


def source_url(base_url: str, year: int) -> str:
    return f"{base_url.rstrip('/')}/Ano-{year}.csv.zip"


def _previous_source_files(storage: Storage) -> dict[int, dict[str, object]]:
    """`source_files` of the current `_LATEST` run by year; empty on the first run (REQ-23)."""
    try:
        latest = read_latest(storage, PRODUCER, DATASET)
    except PackageNotFoundError:
        return {}
    # The reader checks the files a manifest lists; only this job knows which ones the dataset must have.
    missing = {EXPENSE_MESSAGE, SOURCE_FILE_MESSAGE} - {entry.message for entry in latest.files}
    if missing:
        raise PackageIntegrityError(f"run {latest.run_id} does not list {', '.join(sorted(missing))}")
    return {row["year"]: row for row in latest.read_table(SOURCE_FILE_MESSAGE).to_pylist()}


def _read_raw(storage: Storage, key: str, sha256: str) -> bytes:
    data = storage.read(key)
    if hashlib.sha256(data).hexdigest() != sha256:
        raise RawIntegrityError(f"stored bytes of {key} do not match their hash")
    return data


def _fetch_year(
    year: int,
    *,
    previous: Mapping[str, object],
    settings: Settings,
    storage: Storage,
    clock: Callable[[], datetime],
    fetch: Fetch,
    log: Logger,
) -> FetchedFile:
    url = source_url(settings.ceap_base_url, year)
    try:
        archive = fetch(url)
        fetched_at = clock()
        data = extract_csv(archive)
    except (DownloadError, SchemaMismatch) as error:
        error.year = year
        raise
    sha256 = hashlib.sha256(data).hexdigest()
    key = raw_key(SOURCE, sha256, "csv")
    log.info("source_fetched", year=year, url=url, size_bytes=len(data), sha256=sha256)
    try:
        content = content_sha256(data)
    except SchemaMismatch as error:
        # A file in another format is the evidence needed to study the change: keep it (AD-25).
        put_raw_if_absent(storage, SOURCE, sha256, "csv", data)
        error.year = year
        raise
    # A package from before AD-30 has no `content_sha256`: every file then counts as new.
    if previous.get("content_sha256") == content:
        # Same rows, maybe in another order: keep the file already stored (AD-25), and check it on every run.
        key, sha256 = str(previous["raw_key"]), str(previous["sha256"])
        if not storage.exists(key):
            if hashlib.sha256(data).hexdigest() != sha256:
                raise RawIntegrityError(
                    f"{key} is missing and the source now serves other bytes: restore it from a backup"
                )
            # The documented repair: a missing raw object comes back when the source still serves its bytes.
            put_raw_if_absent(storage, SOURCE, sha256, "csv", data)
            log.info("raw_restored", year=year, raw_key=key)
        stored = _read_raw(storage, key, sha256)
        log.info("raw_reused", year=year, raw_key=key)
        return FetchedFile(year, url, key, sha256, content, len(stored), fetched_at)
    # Raw before the parse: a value that fails there is evidence too (AD-28).
    written = put_raw_if_absent(storage, SOURCE, sha256, "csv", data)
    if not written:
        # An existing key keeps its stored bytes: check them before they are used.
        _read_raw(storage, key, sha256)
    log.info("raw_stored" if written else "raw_already_present", year=year, raw_key=key)
    return FetchedFile(year, url, key, sha256, content, len(data), fetched_at)


def _fetch_all(
    now: datetime, known_years: set[int], fetch_year: Callable[[int], FetchedFile], count: int, log: Logger
) -> list[FetchedFile]:
    """Fetch the last `count` published years, oldest first; the clock year may not be out yet (AD-31)."""
    last_year = now.year
    try:
        newest = fetch_year(last_year)
    except DownloadError as error:
        unpublished = (
            error.status == 404 and now.month <= LAST_MONTH_WITHOUT_CLOCK_YEAR and last_year not in known_years
        )
        if not unpublished:
            raise
        log.warning(YEAR_NOT_PUBLISHED, year=last_year)
        last_year -= 1
        newest = fetch_year(last_year)
    return [*(fetch_year(year) for year in collection_years(last_year, count)[:-1]), newest]


def _parse(file: FetchedFile, storage: Storage, log: Logger) -> pa.Table:
    data = _read_raw(storage, file.raw_key, file.sha256)
    try:
        parsed = parse_expenses(data, file.raw_key, file.year)
    except SchemaMismatch as error:
        error.year = file.year
        raise
    log.info("source_parsed", year=file.year, rows=parsed.row_count)
    return pa.Table.from_pydict(parsed.columns, schema=arrow_schema(EXPENSE_MESSAGE))


def run(
    *,
    settings: Settings,
    storage: Storage,
    clock: Callable[[], datetime],
    run_id: str,
    started_at: datetime,
    fetch: Fetch,
    log: Logger,
) -> Package | None:
    """Collect the last `ceap_years` CEAP files and write one package run; None when nothing changed (AD-30)."""
    previous = _previous_source_files(storage)

    def fetch_year(year: int) -> FetchedFile:
        known = previous.get(year, {})
        return _fetch_year(year, previous=known, settings=settings, storage=storage, clock=clock, fetch=fetch, log=log)

    files = _fetch_all(started_at.astimezone(UTC), set(previous), fetch_year, settings.ceap_years, log)
    known_content = {year: row.get("content_sha256") for year, row in previous.items()}
    if {file.year: file.content_sha256 for file in files} == known_content:
        log.info(NOTHING_CHANGED, dataset=DATASET)
        return None

    known_first_seen = {row["raw_key"]: row["first_seen_run_id"] for row in previous.values()}
    expense_tables = [_parse(file, storage, log) for file in files]
    source_rows = [
        {
            "year": file.year,
            "source_url": file.url,
            "raw_key": file.raw_key,
            "sha256": file.sha256,
            "size_bytes": file.size_bytes,
            "row_count": table.num_rows,
            "fetched_at": utc_timestamp(file.fetched_at),
            # A key the last package does not list (new, or left by a failed run) starts at this run.
            "first_seen_run_id": known_first_seen.get(file.raw_key, run_id),
            "content_sha256": file.content_sha256,
        }
        for file, table in zip(files, expense_tables, strict=True)
    ]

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
        PACKAGE_WRITTEN,
        dataset=DATASET,
        files=[entry.path for entry in package.files],
        rows={entry.path: entry.row_count for entry in package.files},
    )
    return package
