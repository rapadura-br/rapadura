"""`python -m rapadura_ingestion [ceap|partners|office-staff|donations]`: one run of one job, `ceap` by default.

Exit 0 on success, 1 on failure, 2 on an unknown job.
"""

from __future__ import annotations

import argparse
import secrets
import sys
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

from rapadura_contracts.package import new_run_id
from rapadura_contracts.storage import Storage, storage_from_uri

from rapadura_ingestion import donations_job, job, office_staff_job, partners_job
from rapadura_ingestion.fetch import DownloadError, fetch_url, with_retries
from rapadura_ingestion.logging import (
    DOWNLOAD_FAILED,
    DOWNLOAD_RETRY,
    RUN_FAILED,
    SCHEMA_MISMATCH,
    configure_logging,
    get_logger,
)
from rapadura_ingestion.settings import DonationsSettings, OfficeStaffSettings, PartnersSettings, Settings
from rapadura_ingestion.sources.ceap import SchemaMismatch


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _random_hex(size: int) -> str:
    return secrets.token_hex(size)[:size]


def main(
    args: Sequence[str] = (),
    *,
    clock: Callable[[], datetime] = _utc_now,
    hex_source: Callable[[int], str] = _random_hex,
    fetch: job.Fetch = fetch_url,
    storage: Storage | None = None,
) -> int:
    parser = argparse.ArgumentParser(prog="rapadura_ingestion")
    parser.add_argument("job", nargs="?", choices=["ceap", "partners", "office-staff", "donations"], default="ceap")
    name = parser.parse_args(args).job
    configure_logging()
    started_at = clock()
    run_id = new_run_id(lambda: started_at, hex_source)
    log = get_logger(run_id)
    log.info("run_started", job=name)
    try:

        def log_retry(url: str, attempt: int, delay: float, error: DownloadError) -> None:
            log.warning(DOWNLOAD_RETRY, url=url, attempt=attempt, delay_s=delay, status=error.status, error=str(error))

        if name == "partners":
            partners_settings = PartnersSettings()  # type: ignore[call-arg]  # values come from RAPADURA_* variables
            partners_job.run(
                settings=partners_settings,
                storage=storage or storage_from_uri(partners_settings.storage_uri),
                clock=clock,
                run_id=run_id,
                started_at=started_at,
                on_retry=log_retry,
                log=log,
            )
        elif name == "donations":
            donations_settings = DonationsSettings()  # type: ignore[call-arg]  # values come from RAPADURA_* variables
            donations_job.run(
                settings=donations_settings,
                storage=storage or storage_from_uri(donations_settings.storage_uri),
                clock=clock,
                run_id=run_id,
                started_at=started_at,
                on_retry=log_retry,
                log=log,
            )
        elif name == "office-staff":
            staff_settings = OfficeStaffSettings()  # type: ignore[call-arg]  # values come from RAPADURA_* variables
            office_staff_job.run(
                settings=staff_settings,
                storage=storage or storage_from_uri(staff_settings.storage_uri),
                clock=clock,
                run_id=run_id,
                started_at=started_at,
                on_retry=log_retry,
                log=log,
            )
        else:
            settings = Settings()  # type: ignore[call-arg]  # values come from RAPADURA_* variables
            job.run(
                settings=settings,
                storage=storage or storage_from_uri(settings.storage_uri),
                clock=clock,
                run_id=run_id,
                started_at=started_at,
                fetch=with_retries(fetch, delays=settings.download_retry_delays_s, on_retry=log_retry),
                log=log,
            )
    except DownloadError as error:
        log.error(DOWNLOAD_FAILED, year=error.year, status=error.status, error=str(error))
        return 1
    except SchemaMismatch as error:
        log.error(SCHEMA_MISMATCH, year=error.year, column=error.column, line=error.line, error=str(error))
        return 1
    except Exception as error:
        log.error(RUN_FAILED, error_type=type(error).__name__, error=str(error))
        return 1
    log.info("run_finished")
    return 0


if __name__ == "__main__":  # pragma: no cover - runs in a subprocess in test_job.py
    raise SystemExit(main(sys.argv[1:]))
