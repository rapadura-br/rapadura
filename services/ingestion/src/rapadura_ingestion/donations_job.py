"""Donations job (INIT-04): campaign income published by the TSE, cut to the CEAP deputies -> `campaign_donations`.

The zip of an election has about 0.5 GB and the job needs one file of it, so it reads only that part, in place. The
originals list people unrelated to the CEAP and are never stored (LS-REQ-06): the package keeps their hash.
"""

from __future__ import annotations

import hashlib
import io
import zipfile
import zlib
from collections import defaultdict
from collections.abc import Callable
from datetime import datetime
from typing import IO

import pyarrow as pa
from rapadura_contracts.package import Package, PackageNotFoundError, PackageWriter, read_latest, utc_timestamp
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import Storage
from structlog.typing import FilteringBoundLogger

from rapadura_ingestion import __version__
from rapadura_ingestion.fetch import DownloadError, OnRetry, fetch_url, open_remote, with_retries
from rapadura_ingestion.job import DATASET as CEAP_DATASET
from rapadura_ingestion.job import PRODUCER
from rapadura_ingestion.logging import NOTHING_CHANGED, PACKAGE_WRITTEN
from rapadura_ingestion.person_keys import PersonKeys
from rapadura_ingestion.settings import DonationsSettings
from rapadura_ingestion.sources.ceap import EXPENSE_MESSAGE, SchemaMismatch
from rapadura_ingestion.sources.donations import (
    DONATION_MESSAGE,
    SOURCE_FILE_MESSAGE,
    ParsedDonations,
    Person,
    parse_civil_names,
    parse_donations,
)

DATASET = "campaign_donations"
MESSAGES = (DONATION_MESSAGE, SOURCE_FILE_MESSAGE)
# The general elections behind the mandates in the CEAP years. Add the next one when the TSE publishes it.
ELECTIONS = (2022, 2026)


class _Hashing(io.RawIOBase):
    """SHA-256 and size of what goes through."""

    def __init__(self, stream: IO[bytes]) -> None:
        self._stream = stream
        self._digest = hashlib.sha256()
        self.size_bytes = 0

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: memoryview[int], /) -> int:  # type: ignore[override]
        data = self._stream.read(len(buffer))
        buffer[: len(data)] = data
        self._digest.update(data)
        self.size_bytes += len(data)
        return len(data)

    @property
    def sha256(self) -> str:
        return self._digest.hexdigest()


def _ceap_deputies(ceap: Package) -> set[tuple[str, str]]:
    """Id and state of every deputy; leadership rows have no id."""
    pairs = (
        ceap.read_table(EXPENSE_MESSAGE)
        .select(["deputy_registration_id", "state"])
        .group_by(["deputy_registration_id", "state"])
    )
    rows = pairs.aggregate([]).to_pylist()
    return {(row["deputy_registration_id"], row["state"]) for row in rows if row["deputy_registration_id"]}


def _same_donations(storage: Storage, rows: list[dict[str, object]], key_id: str) -> bool:
    """The TSE writes the files again every few days with another date in each line, so what counts is what is kept."""
    try:
        latest = read_latest(storage, PRODUCER, DATASET, required_messages=MESSAGES)
    except PackageNotFoundError:
        return False
    if {row["key_id"] for row in latest.read_table(SOURCE_FILE_MESSAGE).to_pylist()} != {key_id}:
        return False

    def facts(donations: list[dict[str, object]]) -> set[tuple[object, ...]]:
        return {
            tuple(value for name, value in sorted(row.items()) if name not in {"source_sha256", "source_line"})
            for row in donations
        }

    return facts(latest.read_table(DONATION_MESSAGE).to_pylist()) == facts(rows)


def _read_election(
    year: int,
    url: str,
    file_name: str,
    deputies: dict[Person, set[str]],
    keys: PersonKeys,
    *,
    delays: tuple[float, ...],
    on_retry: OnRetry,
) -> tuple[ParsedDonations, _Hashing]:
    try:
        with open_remote(url, delays=delays, on_retry=on_retry) as remote, zipfile.ZipFile(remote) as bundle:
            if file_name not in bundle.namelist():
                raise SchemaMismatch(f"the zip of {year} does not have {file_name}")
            with bundle.open(file_name) as member:
                original = _Hashing(member)
                parsed = parse_donations(io.BufferedReader(original, 1 << 20), year, deputies, keys)
                return parsed, original
    except DownloadError:
        raise
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError) as error:
        raise SchemaMismatch(f"the zip of {year} is not readable") from error


def run(
    *,
    settings: DonationsSettings,
    storage: Storage,
    clock: Callable[[], datetime],
    run_id: str,
    started_at: datetime,
    on_retry: OnRetry,
    log: FilteringBoundLogger,
) -> Package | None:
    """Write one package with every election; None when the donations kept are the ones of the last package."""
    ceap = read_latest(storage, PRODUCER, CEAP_DATASET, required_messages=(EXPENSE_MESSAGE,))
    keys = PersonKeys(settings.person_key_secret.get_secret_value())
    in_ceap = _ceap_deputies(ceap)
    delays = settings.download_retry_delays_s

    content = with_retries(fetch_url, delays=delays, on_retry=on_retry)(settings.deputies_url)
    names, count = parse_civil_names(io.BytesIO(content))
    deputies: dict[Person, set[str]] = defaultdict(set)
    for deputy, state in in_ceap:
        if deputy in names:
            deputies[names[deputy], state].add(deputy)
    if not deputies:
        raise SchemaMismatch("the list of deputies has none of the CEAP deputies")
    sources: list[dict[str, object]] = [
        {
            "election_year": None,
            "source_url": settings.deputies_url,
            "file_name": settings.deputies_url.rsplit("/", 1)[-1],
            "size_bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
            "row_count": count,
            "kept_row_count": sum(map(len, deputies.values())),
            "fetched_at": utc_timestamp(clock()),
            "key_id": keys.key_id,
        }
    ]

    donations: list[dict[str, object]] = []
    for year in ELECTIONS:
        url = f"{settings.tse_base_url}/prestacao_de_contas_eleitorais_candidatos_{year}.zip"
        file_name = f"receitas_candidatos_{year}_BRASIL.csv"
        parsed, original = _read_election(year, url, file_name, deputies, keys, delays=delays, on_retry=on_retry)
        donations.extend({**row, "source_sha256": original.sha256} for row in parsed.rows)
        sources.append(
            {
                "election_year": year,
                "source_url": url,
                "file_name": file_name,
                "size_bytes": original.size_bytes,
                "sha256": original.sha256,
                "row_count": parsed.row_count,
                "kept_row_count": len(parsed.rows),
                "fetched_at": utc_timestamp(clock()),
                "key_id": keys.key_id,
            }
        )
        log.info(
            "source_parsed",
            file=file_name,
            sha256=original.sha256,
            rows=parsed.row_count,
            kept=len(parsed.rows),
            deputies=len({deputy for deputy, _ in in_ceap}),
            matched=len(parsed.matched),
            ambiguous=len(parsed.ambiguous),
        )
    if _same_donations(storage, donations, keys.key_id):
        log.info(NOTHING_CHANGED, dataset=DATASET)
        return None

    writer = PackageWriter(
        storage=storage,
        producer=PRODUCER,
        dataset=DATASET,
        producer_version=__version__,
        run_id=run_id,
        started_at=started_at,
        inputs=(ceap,),
    )
    for message, rows in ((DONATION_MESSAGE, donations), (SOURCE_FILE_MESSAGE, sources)):
        writer.write_table(message, pa.Table.from_pylist(rows, schema=arrow_schema(message)))
    package = writer.commit(finished_at=clock())
    log.info(PACKAGE_WRITTEN, dataset=DATASET, rows={entry.path: entry.row_count for entry in package.files})
    return package
