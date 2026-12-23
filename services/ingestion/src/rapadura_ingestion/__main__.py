"""`python -m rapadura_ingestion`: one ingestion run. Exit 0 on success, 1 on failure."""

from __future__ import annotations

import secrets
from collections.abc import Callable
from datetime import UTC, datetime

from rapadura_contracts.package import new_run_id
from rapadura_contracts.storage import Storage, storage_from_uri

from rapadura_ingestion import job
from rapadura_ingestion.fetch import DownloadError, fetch_url, with_retries
from rapadura_ingestion.logging import (
    DOWNLOAD_FAILED,
    DOWNLOAD_RETRY,
    RUN_FAILED,
    SCHEMA_MISMATCH,
    configure_logging,
    get_logger,
)
from rapadura_ingestion.settings import Settings
from rapadura_ingestion.sources.ceap import SchemaMismatch


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _random_hex(size: int) -> str:
    return secrets.token_hex(size)[:size]


def main(
    *,
    clock: Callable[[], datetime] = _utc_now,
    hex_source: Callable[[int], str] = _random_hex,
    fetch: job.Fetch = fetch_url,
    storage: Storage | None = None,
) -> int:
    configure_logging()
    started_at = clock()
    run_id = new_run_id(lambda: started_at, hex_source)
    log = get_logger(run_id)
    log.info("run_started")
    try:
        settings = Settings()  # type: ignore[call-arg]  # values come from RAPADURA_* variables

        def log_retry(url: str, attempt: int, delay: float, error: DownloadError) -> None:
            log.warning(DOWNLOAD_RETRY, url=url, attempt=attempt, delay_s=delay, status=error.status, error=str(error))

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
    raise SystemExit(main())
