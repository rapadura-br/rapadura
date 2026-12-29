"""Office staff job (INIT-04): employees file of the Câmara open data -> `office_staff` package.

The pages of each deputy have the whole history, but the robots.txt of that site refuses robots there. The open data
file is made for download and has only the present, so the job keeps the history itself, one file after the other.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import datetime

import pyarrow as pa
from rapadura_contracts.package import Package, PackageNotFoundError, PackageWriter, read_latest, utc_timestamp
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import Storage
from structlog.typing import FilteringBoundLogger

from rapadura_ingestion import __version__
from rapadura_ingestion.fetch import OnRetry, fetch_dated, with_retries
from rapadura_ingestion.job import PRODUCER
from rapadura_ingestion.logging import NOTHING_CHANGED, PACKAGE_WRITTEN
from rapadura_ingestion.person_keys import PersonKeys
from rapadura_ingestion.settings import OfficeStaffSettings
from rapadura_ingestion.sources.office_staff import SOURCE_FILE_MESSAGE, STAFF_MESSAGE, merge_history, parse_staff

DATASET = "office_staff"
MESSAGES = (STAFF_MESSAGE, SOURCE_FILE_MESSAGE)


def _previous(storage: Storage) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Rows of the last package; empty on the first run. A damaged package stops the run: the history is only there."""
    try:
        latest = read_latest(storage, PRODUCER, DATASET, required_messages=MESSAGES)
    except PackageNotFoundError:
        return [], []
    return latest.read_table(STAFF_MESSAGE).to_pylist(), latest.read_table(SOURCE_FILE_MESSAGE).to_pylist()


def run(
    *,
    settings: OfficeStaffSettings,
    storage: Storage,
    clock: Callable[[], datetime],
    run_id: str,
    started_at: datetime,
    on_retry: OnRetry,
    log: FilteringBoundLogger,
) -> Package | None:
    """Write one package from the file of the day; None when the last package already has it or a newer one."""
    keys = PersonKeys(settings.person_key_secret.get_secret_value())
    staff, sources = _previous(storage)
    url = settings.office_staff_url
    fetch = with_retries(fetch_dated, delays=settings.download_retry_delays_s, on_retry=on_retry)
    content, modified_at = fetch(url)
    fetched_at = clock()
    sha256 = hashlib.sha256(content).hexdigest()
    file_date = modified_at.date().isoformat()

    newest = max(sources, key=lambda row: str(row["file_date"]), default=None)
    if newest:
        known = (newest["file_date"], newest["sha256"], newest["key_id"]) == (file_date, sha256, keys.key_id)
        if known or file_date < str(newest["file_date"]):
            log.info(NOTHING_CHANGED, dataset=DATASET)
            return None

    parsed = parse_staff(content, keys)
    log.info("source_parsed", file_date=file_date, sha256=sha256, rows=parsed.row_count, kept=len(parsed.rows))
    source = {
        "file_date": file_date,
        "source_url": url,
        "size_bytes": len(content),
        "sha256": sha256,
        "row_count": parsed.row_count,
        "kept_row_count": len(parsed.rows),
        "fetched_at": utc_timestamp(fetched_at),
        "key_id": keys.key_id,
    }
    kept = [
        {**row, "key_id": keys.key_id} for row in sources if row["sha256"] != sha256 or row["file_date"] != file_date
    ]
    tables = {
        STAFF_MESSAGE: merge_history(staff, parsed, file_date=file_date, sha256=sha256, keys=keys),
        SOURCE_FILE_MESSAGE: [*kept, source],
    }
    writer = PackageWriter(
        storage=storage,
        producer=PRODUCER,
        dataset=DATASET,
        producer_version=__version__,
        run_id=run_id,
        started_at=started_at,
    )
    for message, rows in tables.items():
        writer.write_table(message, pa.Table.from_pylist(rows, schema=arrow_schema(message)))
    package = writer.commit(finished_at=clock())
    log.info(PACKAGE_WRITTEN, dataset=DATASET, rows={entry.path: entry.row_count for entry in package.files})
    return package
