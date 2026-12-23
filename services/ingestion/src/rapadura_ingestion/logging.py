"""JSON-lines logs on stdout: `ts`, `level`, `service`, `run_id`, `event`, then extra fields (E01-REQ-19)."""

from __future__ import annotations

import sys
from typing import TextIO, cast

import structlog
from structlog.typing import FilteringBoundLogger

SERVICE = "ingestion"
_INFO = 20

# Main events of a run: alerts and tests rely on these names.
PACKAGE_WRITTEN = "package_written"
NOTHING_CHANGED = "nothing_changed"
YEAR_NOT_PUBLISHED = "year_not_published"
DOWNLOAD_RETRY = "download_retry"
DOWNLOAD_FAILED = "download_failed"
SCHEMA_MISMATCH = "schema_mismatch"
RUN_FAILED = "run_failed"


def configure_logging(stream: TextIO | None = None) -> None:
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True, key="ts"),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(sort_keys=False),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(_INFO),
        logger_factory=structlog.PrintLoggerFactory(file=stream or sys.stdout),
        cache_logger_on_first_use=False,
    )


def get_logger(run_id: str) -> FilteringBoundLogger:
    """Logger bound to the run: the run id exists before the first download (arch-epic flows)."""
    return cast(FilteringBoundLogger, structlog.get_logger()).bind(service=SERVICE, run_id=run_id)
