"""Partners job (INIT-04): Receita partner files, cut to the CEAP suppliers -> `company_partners` package.

The originals list millions of people unrelated to the CEAP, so they are read from a temporary folder, one at a
time, and never stored: the package keeps their hash and the lines that matter, with an opaque key in place of the CPF.

The files come from the Receita server, or from a folder where a person saved them with a browser (LS-REQ-25).
"""

from __future__ import annotations

import hashlib
import re
import tempfile
import zipfile
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pyarrow as pa
from rapadura_contracts.package import Package, PackageNotFoundError, PackageWriter, read_latest, utc_timestamp
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import Storage
from structlog.typing import FilteringBoundLogger

from rapadura_ingestion import __version__
from rapadura_ingestion.fetch import OnRetry, download, list_folder, with_retries
from rapadura_ingestion.job import DATASET as CEAP_DATASET
from rapadura_ingestion.job import PRODUCER
from rapadura_ingestion.logging import NOTHING_CHANGED, PACKAGE_WRITTEN
from rapadura_ingestion.person_keys import PersonKeys, normalize_supplier_name
from rapadura_ingestion.settings import PartnersSettings
from rapadura_ingestion.sources.ceap import EXPENSE_MESSAGE, SchemaMismatch
from rapadura_ingestion.sources.partners import (
    FILE_NAMES,
    PARTNER_MESSAGE,
    SOURCE_FILE_MESSAGE,
    SUPPLIER_NAME_MESSAGE,
    ParsedPartners,
    RemoteFile,
    check_file_names,
    is_month,
    latest_month,
    parse_partners,
    partner_files,
)

DATASET = "company_partners"
MESSAGES = (PARTNER_MESSAGE, SUPPLIER_NAME_MESSAGE, SOURCE_FILE_MESSAGE)

_PUNCTUATION = re.compile(r"[^0-9A-Z]")
_CPF = re.compile(r"[0-9]{11}")
_CNPJ = re.compile(r"[0-9A-Z]{12}[0-9]{2}")


@dataclass(frozen=True, slots=True)
class Supplier:
    """A document and a name as the CEAP writes them, with one expense that has both."""

    document: str
    name: str
    expense_record_key: str

    @property
    def root(self) -> str | None:
        return self.document[:8] if _CNPJ.fullmatch(self.document) else None


@dataclass(frozen=True, slots=True)
class SavedFiles:
    """The ten files of one month, downloaded by a person. The job only reads the folder."""

    folder: Path
    month: str

    def __post_init__(self) -> None:
        if not is_month(self.month):
            raise ValueError("the month must be written as YYYY-MM")


def ceap_suppliers(ceap: Package) -> list[Supplier]:
    """Every pair of document and normalized name, sorted. Documents that are neither CPF nor CNPJ are left out."""
    columns = ["supplier_document", "supplier_name"]
    pairs = (
        ceap.read_table(EXPENSE_MESSAGE)
        .select([*columns, "record_key"])
        .group_by(columns)
        .aggregate([("record_key", "min")])
    )
    suppliers: dict[tuple[str, str], str] = {}
    for row in pairs.to_pylist():
        document = _PUNCTUATION.sub("", row["supplier_document"].upper())
        if _CPF.fullmatch(document) or _CNPJ.fullmatch(document):
            pair = (document, normalize_supplier_name(row["supplier_name"]))
            key = row["record_key_min"]
            suppliers[pair] = min(key, suppliers.get(pair, key))
    return [Supplier(document, name, key) for (document, name), key in sorted(suppliers.items())]


def supplier_names(suppliers: list[Supplier], roots_found: set[str], keys: PersonKeys) -> list[dict[str, object]]:
    """Keys of the suppliers that are a person, or a company with no line in the partner files."""
    return [
        {
            "expense_record_key": supplier.expense_record_key,
            "name_key": keys.name_key(supplier.name),
            "person_key": None if supplier.root else keys.person_key(supplier.name, supplier.document[3:9]),
        }
        for supplier in suppliers
        if supplier.name and supplier.root not in roots_found
    ]


def _previous_sources(storage: Storage) -> list[dict[str, object]]:
    """The files the last package was made from; empty on the first run."""
    try:
        latest = read_latest(storage, PRODUCER, DATASET, required_messages=MESSAGES)
    except PackageNotFoundError:
        return []
    rows: list[dict[str, object]] = latest.read_table(SOURCE_FILE_MESSAGE).to_pylist()
    return rows


def _version(rows: list[dict[str, object]], fingerprint: str) -> set[tuple[object, ...]]:
    """What decides whether a run repeats the last one. `fingerprint` is the column that tells file versions apart."""
    names = ("month", "file_name", fingerprint, "size_bytes", "key_id", "suppliers_digest")
    return {tuple(row[name] for name in names) for row in rows}


def _saved_hashes(saved: SavedFiles) -> dict[RemoteFile, str]:
    """The files of the folder, in order, with their SHA-256."""
    check_file_names([path.name for path in saved.folder.iterdir()])
    hashes: dict[RemoteFile, str] = {}
    for name in FILE_NAMES:
        with (saved.folder / name).open("rb") as handle:
            sha256 = hashlib.file_digest(handle, "sha256").hexdigest()
            hashes[RemoteFile(name, handle.tell(), etag="")] = sha256
    return hashes


def _parse_archive(path: Path, file_name: str, roots: set[str], keys: PersonKeys) -> ParsedPartners:
    try:
        with zipfile.ZipFile(path) as bundle:
            members = [info for info in bundle.infolist() if not info.is_dir()]
            if len(members) != 1:
                raise SchemaMismatch(f"{file_name} must hold exactly one file, found {len(members)}")
            with bundle.open(members[0]) as stream:
                return parse_partners(stream, file_name, roots, keys)
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError) as error:
        raise SchemaMismatch(f"{file_name} is not a readable zip file") from error


def run(
    *,
    settings: PartnersSettings,
    storage: Storage,
    clock: Callable[[], datetime],
    run_id: str,
    started_at: datetime,
    on_retry: OnRetry,
    log: FilteringBoundLogger,
    saved: SavedFiles | None = None,
) -> Package | None:
    """Write one package; None when neither the files nor the suppliers changed (LS-REQ-04).

    Without `saved`, it reads the newest month of the server. With it, the job makes no request.
    """
    ceap = read_latest(storage, PRODUCER, CEAP_DATASET, required_messages=(EXPENSE_MESSAGE,))
    keys = PersonKeys(settings.person_key_secret.get_secret_value())
    suppliers = ceap_suppliers(ceap)
    roots = {supplier.root for supplier in suppliers if supplier.root}
    digest = keys.digest_of(f"{supplier.document}:{supplier.name}" for supplier in suppliers)

    delays = settings.download_retry_delays_s
    base_url = settings.receita_base_url
    previous = _previous_sources(storage)
    hashes: dict[RemoteFile, str] = {}
    if saved:
        month = saved.month
        newest = max((str(row["month"]) for row in previous), default=month)
        if month < newest:
            raise ValueError(f"the last package has {newest}, newer than {month}")
        hashes = _saved_hashes(saved)
        files = list(hashes)
    else:
        read_folder = with_retries(list_folder, delays=delays, on_retry=on_retry)
        month = latest_month(read_folder(f"{base_url}/"))
        files = partner_files(read_folder(f"{base_url}/{month}/"))
    log.info(
        "month_listed",
        month=month,
        size_bytes=sum(file.size_bytes for file in files),
        companies=len(roots),
        by_hand=saved is not None,
    )
    current: list[dict[str, object]] = [
        {
            "month": month,
            "file_name": file.name,
            "etag": file.etag,
            "sha256": hashes.get(file),
            "size_bytes": file.size_bytes,
            "key_id": keys.key_id,
            "suppliers_digest": digest,
        }
        for file in files
    ]
    # A saved file has no ETag, and the hash of a remote one is only known after the download.
    fingerprint = "sha256" if saved else "etag"
    if _version(current, fingerprint) == _version(previous, fingerprint):
        log.info(NOTHING_CHANGED, dataset=DATASET)
        return None

    partner_rows: list[dict[str, object]] = []
    source_rows: list[dict[str, object]] = []
    roots_found: set[str] = set()

    def collect(file: RemoteFile, folder: Path) -> None:
        url = f"{base_url}/{month}/{file.name}"
        path = folder / file.name
        if saved:
            sha256 = hashes[file]
        else:
            sha256 = with_retries(
                lambda address: download(address, path, size_bytes=file.size_bytes, etag=file.etag),
                delays=delays,
                on_retry=on_retry,
            )(url)
        fetched_at = clock()
        parsed = _parse_archive(path, file.name, roots, keys)
        if not saved:
            path.unlink()
        partner_rows.extend(parsed.rows)
        roots_found.update(parsed.roots_found)
        source_rows.append(
            {
                "month": month,
                "file_name": file.name,
                "source_url": url,
                "etag": file.etag,
                "size_bytes": file.size_bytes,
                "sha256": sha256,
                "row_count": parsed.row_count,
                "kept_row_count": len(parsed.rows),
                "fetched_at": utc_timestamp(fetched_at),
                "key_id": keys.key_id,
                "suppliers_digest": digest,
            }
        )
        log.info("source_parsed", file=file.name, sha256=sha256, rows=parsed.row_count, kept=len(parsed.rows))

    if saved:
        for file in files:
            collect(file, saved.folder)
    else:
        with tempfile.TemporaryDirectory(prefix="rapadura-partners-") as folder:
            for file in files:
                collect(file, Path(folder))

    writer = PackageWriter(
        storage=storage,
        producer=PRODUCER,
        dataset=DATASET,
        producer_version=__version__,
        run_id=run_id,
        started_at=started_at,
        inputs=(ceap,),
    )
    tables = {
        PARTNER_MESSAGE: partner_rows,
        SUPPLIER_NAME_MESSAGE: supplier_names(suppliers, roots_found, keys),
        SOURCE_FILE_MESSAGE: source_rows,
    }
    for message, rows in tables.items():
        writer.write_table(message, pa.Table.from_pylist(rows, schema=arrow_schema(message)))
    package = writer.commit(finished_at=clock())
    log.info(PACKAGE_WRITTEN, dataset=DATASET, rows={entry.path: entry.row_count for entry in package.files})
    return package
