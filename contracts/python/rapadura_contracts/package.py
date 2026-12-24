"""Package protocol (AD-15, AD-16, AD-30): run id, writer, latest-run reader and raw put.

Layout under the storage root:

- `<producer>/<dataset>/v<major>/<run_id>/{<rows>.parquet, _manifest.json}` and `<producer>/<dataset>/v<major>/_LATEST`
- `rapadura-raw/<source>/<sha256>.<ext>` for original files, written once (INV-8)

A producer writes every Parquet file, then `_manifest.json`, then `_LATEST`. `PackageWriter.commit` is the only
code path that writes the last two.
"""

from __future__ import annotations

import hashlib
import io
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pyarrow as pa
import pyarrow.parquet as pq
from google.protobuf import json_format, message_factory

from rapadura_contracts.schema import arrow_schema, message_descriptor
from rapadura_contracts.storage import Storage

MANIFEST_FILE = "_manifest.json"
LATEST_FILE = "_LATEST"
MANIFEST_MESSAGE = "rapadura.package.v1.Manifest"
RAW_ROOT = "rapadura-raw"

_HEX = re.compile(r"[0-9a-f]+")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_NAME = re.compile(r"[a-z][a-z0-9_]*")


class TableSchemaError(ValueError):
    """A table handed to the writer does not have the schema of its row message (AD-14)."""


class PackageNotFoundError(LookupError):
    """The dataset has no `_LATEST` yet."""


class PackageIntegrityError(RuntimeError):
    """The run in `_LATEST` has no valid manifest, or a listed file is absent or has another SHA-256 (REQ-13)."""


class RunExistsError(RuntimeError):
    """The run id already names stored files; a producer never replaces them (REQ-15)."""


def utc_timestamp(moment: datetime) -> str:
    """UTC ISO 8601 with `Z`, second precision: `2026-12-18T03:00:00Z`."""
    if moment.tzinfo is None:
        raise ValueError("timestamps must be timezone-aware")
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_run_id(clock: Callable[[], datetime], hex_source: Callable[[int], str]) -> str:
    """UTC start time plus 4 random hex characters, e.g. `20261218T030000Z-a1b2` (AD-15, B-1)."""
    suffix = hex_source(4)
    if len(suffix) != 4 or not _HEX.fullmatch(suffix):
        raise ValueError(f"hex_source(4) must return 4 lowercase hex characters, got {suffix!r}")
    moment = clock()
    if moment.tzinfo is None:
        raise ValueError("the clock must return timezone-aware datetimes")
    return f"{moment.astimezone(UTC):%Y%m%dT%H%M%SZ}-{suffix}"


def dataset_prefix(producer: str, dataset: str, schema_version: int = 1) -> str:
    for name in (producer, dataset):
        if not _NAME.fullmatch(name):
            raise ValueError(f"invalid producer or dataset name: {name!r}")
    return f"{producer}/{dataset}/v{schema_version}"


def file_name_for(message_name: str) -> str:
    """Parquet file of a row message: snake_case plural, e.g. `SourceFile` -> `source_files.parquet`."""
    short = message_name.rsplit(".", 1)[-1]
    return re.sub(r"(?<!^)(?=[A-Z])", "_", short).lower() + "s.parquet"


def raw_key(source: str, sha256: str, ext: str) -> str:
    """`rapadura-raw/<source>/<sha256>.<ext>` (AD-16)."""
    if not _NAME.fullmatch(source) or not _SHA256.fullmatch(sha256) or not _NAME.fullmatch(ext):
        raise ValueError(f"invalid raw key parts: {source!r}, {sha256!r}, {ext!r}")
    return f"{RAW_ROOT}/{source}/{sha256}.{ext}"


def put_raw_if_absent(storage: Storage, source: str, sha256: str, ext: str, data: bytes) -> bool:
    """Store an original file by content. Return False, keeping the stored bytes, when the key exists (INV-8)."""
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError("sha256 does not match the raw bytes")
    return storage.put_if_absent(raw_key(source, sha256, ext), data)


@dataclass(frozen=True, slots=True)
class PackageFile:
    """One `File` entry of a manifest."""

    path: str
    message: str
    row_count: int
    size_bytes: int
    sha256: str


def _schema_fits(actual: pa.Schema | pa.StructType, expected: pa.Schema | pa.StructType) -> bool:
    """Additive compatibility (AD-14, AD-36), inside structs too.

    A field only one side has is nullable. A field both have keeps its type, and is never nullable where the contract
    requires it. A repeated name is ambiguous, so it never fits.
    """
    found = {column.name: column for column in actual}
    known = {column.name: column for column in expected}
    return len(found) == len(actual) and all(
        _field_fits(found[name], known[name])
        if name in found and name in known
        else (found.get(name) or known[name]).nullable
        for name in found.keys() | known.keys()
    )


def _field_fits(actual: pa.Field, expected: pa.Field) -> bool:
    if actual.nullable and not expected.nullable:
        return False
    if pa.types.is_list(actual.type) and pa.types.is_list(expected.type):
        return _field_fits(actual.type.value_field, expected.type.value_field)
    if pa.types.is_struct(actual.type) and pa.types.is_struct(expected.type):
        return _schema_fits(actual.type, expected.type)
    return bool(actual.type == expected.type)


@dataclass(frozen=True, slots=True)
class Package:
    """A committed run, resolved through `_LATEST`."""

    storage: Storage
    prefix: str
    run_id: str
    manifest: dict[str, object]
    manifest_sha256: str
    files: tuple[PackageFile, ...]

    def read_table(self, message_name: str) -> pa.Table:
        """Read the Parquet file of a row message listed in the manifest."""
        for entry in self.files:
            if entry.message == message_name:
                return pq.read_table(io.BytesIO(self._verified_bytes(entry)))
        raise KeyError(f"{message_name} is not in run {self.run_id}")

    def verify(self, *, required_messages: tuple[str, ...] = ()) -> None:
        """Check all listed files for integrity and required messages against the current descriptor."""
        messages = {entry.message for entry in self.files}
        missing = set(required_messages) - messages
        if missing:
            raise PackageIntegrityError(f"run {self.run_id} lacks required messages: {sorted(missing)}")
        if len(messages) != len(self.files) or len({entry.path for entry in self.files}) != len(self.files):
            raise PackageIntegrityError(f"run {self.run_id} repeats a file path or message")
        for entry in self.files:
            if entry.path != file_name_for(entry.message):
                raise PackageIntegrityError(f"invalid file path for {entry.message} in run {self.run_id}")
            data = self._verified_bytes(entry)
            try:
                metadata = pq.read_metadata(io.BytesIO(data))
                expected = arrow_schema(entry.message) if entry.message in required_messages else None
            except (KeyError, pa.ArrowInvalid, OSError) as error:
                raise PackageIntegrityError(f"invalid Parquet or message in run {self.run_id}") from error
            if expected is not None and not _schema_fits(metadata.schema.to_arrow_schema(), expected):
                raise PackageIntegrityError(f"schema of {entry.path} differs from {entry.message}")
            if len(data) != entry.size_bytes or metadata.num_rows != entry.row_count:
                raise PackageIntegrityError(f"size or row count of {entry.path} differs from the manifest")

    def _verified_bytes(self, entry: PackageFile) -> bytes:
        try:
            data = self.storage.read(f"{self.prefix}/{self.run_id}/{entry.path}")
        except FileNotFoundError as error:
            raise PackageIntegrityError(f"{entry.path} of run {self.run_id} is missing") from error
        if hashlib.sha256(data).hexdigest() != entry.sha256:
            raise PackageIntegrityError(f"SHA-256 of {entry.path} in run {self.run_id} differs from the manifest")
        return data


def _manifest_bytes(manifest: dict[str, object]) -> bytes:
    """proto3 JSON of `rapadura.package.v1.Manifest`, built from the descriptor set (AD-30)."""
    message_class = message_factory.GetMessageClass(message_descriptor(MANIFEST_MESSAGE))
    message = json_format.ParseDict(manifest, message_class())
    return (json_format.MessageToJson(message, indent=2) + "\n").encode("utf-8")


def _parse_manifest(data: bytes) -> dict[str, object]:
    message_class = message_factory.GetMessageClass(message_descriptor(MANIFEST_MESSAGE))
    message = json_format.Parse(data.decode("utf-8"), message_class())
    return json_format.MessageToDict(message, always_print_fields_with_no_presence=True)


@dataclass
class PackageWriter:
    """Writes one run: `write_table` for each row message, then `commit` (AD-15)."""

    storage: Storage
    producer: str
    dataset: str
    producer_version: str
    run_id: str
    started_at: datetime
    schema_version: int = 1
    inputs: tuple[Package, ...] = ()
    _files: list[PackageFile] = field(default_factory=list, init=False)
    _committed: bool = field(default=False, init=False)

    @property
    def prefix(self) -> str:
        return dataset_prefix(self.producer, self.dataset, self.schema_version)

    @property
    def run_prefix(self) -> str:
        return f"{self.prefix}/{self.run_id}"

    def write_table(self, message_name: str, table: pa.Table) -> PackageFile:
        """Write `table` as the Parquet file of `message_name`; refuse any schema but `arrow_schema(message_name)`."""
        if self._committed:
            raise RuntimeError("the run is already committed")
        expected = arrow_schema(message_name)
        if not table.schema.equals(expected, check_metadata=False):
            raise TableSchemaError(f"table schema differs from {message_name}:\n{table.schema}\nexpected:\n{expected}")
        path = file_name_for(message_name)
        if any(entry.path == path for entry in self._files):
            raise ValueError(f"{path} is already written in run {self.run_id}")
        buffer = io.BytesIO()
        pq.write_table(table, buffer)
        data = buffer.getvalue()
        self._create(path, data)
        entry = PackageFile(
            path=path,
            message=message_name,
            row_count=table.num_rows,
            size_bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
        )
        self._files.append(entry)
        return entry

    def _create(self, name: str, data: bytes) -> None:
        if not self.storage.put_if_absent(f"{self.run_prefix}/{name}", data):
            raise RunExistsError(f"run {self.run_id} already has {name}")

    def commit(self, finished_at: datetime) -> Package:
        """Write `_manifest.json`, then `_LATEST`. Nothing is visible to readers before this call."""
        if self._committed:
            raise RuntimeError("the run is already committed")
        if not self._files:
            raise RuntimeError("a run needs at least one Parquet file")
        manifest: dict[str, object] = {
            "runId": self.run_id,
            "producer": self.producer,
            "producerVersion": self.producer_version,
            "dataset": self.dataset,
            "schemaVersion": self.schema_version,
            "startedAt": utc_timestamp(self.started_at),
            "finishedAt": utc_timestamp(finished_at),
            "files": [
                {
                    "path": entry.path,
                    "message": entry.message,
                    "rowCount": str(entry.row_count),
                    "sizeBytes": str(entry.size_bytes),
                    "sha256": entry.sha256,
                }
                for entry in self._files
            ],
            "inputs": [
                {
                    "dataset": package.manifest["dataset"],
                    "producer": package.manifest["producer"],
                    "runId": package.run_id,
                    "manifestSha256": package.manifest_sha256,
                }
                for package in self.inputs
            ],
        }
        data = _manifest_bytes(manifest)
        self._create(MANIFEST_FILE, data)
        self.storage.write(f"{self.prefix}/{LATEST_FILE}", self.run_id.encode("ascii"))
        self._committed = True
        return Package(
            storage=self.storage,
            prefix=self.prefix,
            run_id=self.run_id,
            manifest=_parse_manifest(data),
            manifest_sha256=hashlib.sha256(data).hexdigest(),
            files=tuple(self._files),
        )


def read_latest(
    storage: Storage, producer: str, dataset: str, schema_version: int = 1, *, required_messages: tuple[str, ...] = ()
) -> Package:
    """Resolve the run in `_LATEST` and check every file it lists (AD-15, REQ-11 to REQ-13).

    Other run folders, with or without a manifest, are never looked at. A damaged run raises
    `PackageIntegrityError`; there is no fallback to an older run, which would hide lost data.
    """
    prefix = dataset_prefix(producer, dataset, schema_version)
    try:
        run_id = storage.read(f"{prefix}/{LATEST_FILE}").decode("ascii").strip()
    except FileNotFoundError as error:
        raise PackageNotFoundError(f"{prefix} has no {LATEST_FILE}") from error
    try:
        data = storage.read(f"{prefix}/{run_id}/{MANIFEST_FILE}")
    except FileNotFoundError as error:
        raise PackageIntegrityError(f"{LATEST_FILE} names run {run_id}, which has no {MANIFEST_FILE}") from error
    try:
        manifest = _parse_manifest(data)
    except (json_format.ParseError, UnicodeDecodeError) as error:
        raise PackageIntegrityError(f"{MANIFEST_FILE} of run {run_id} is not a valid manifest") from error
    if manifest["runId"] != run_id:
        raise PackageIntegrityError(f"{MANIFEST_FILE} of run {run_id} names another run: {manifest['runId']!r}")
    for name, asked in (("producer", producer), ("dataset", dataset), ("schemaVersion", schema_version)):
        if manifest[name] != asked:
            raise PackageIntegrityError(
                f"{MANIFEST_FILE} of run {run_id} has {name} {manifest[name]!r}, expected {asked!r}"
            )
    raw_files = manifest["files"]
    if not isinstance(raw_files, list) or not raw_files:
        raise PackageIntegrityError(f"{MANIFEST_FILE} of run {run_id} lists no files")
    files = tuple(
        PackageFile(
            path=str(item["path"]),
            message=str(item["message"]),
            row_count=int(item["rowCount"]),
            size_bytes=int(item["sizeBytes"]),
            sha256=str(item["sha256"]),
        )
        for item in raw_files
    )
    package = Package(
        storage=storage,
        prefix=prefix,
        run_id=run_id,
        manifest=manifest,
        manifest_sha256=hashlib.sha256(data).hexdigest(),
        files=files,
    )
    package.verify(required_messages=required_messages)
    return package
