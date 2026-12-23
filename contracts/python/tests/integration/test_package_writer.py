"""P0-001 (writer side), E01-REQ-05/07: Parquet first, then `_manifest.json`, then `_LATEST`; manifest matches files."""

import hashlib
import io
import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from rapadura_contracts.package import (
    PackageNotFoundError,
    PackageWriter,
    RunExistsError,
    TableSchemaError,
    file_name_for,
    new_run_id,
    put_raw_if_absent,
    raw_key,
    read_latest,
)
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import FileStorage

pytestmark = [pytest.mark.integration, pytest.mark.p0]

SOURCE_FILE = "rapadura.collections_ceap.v1.SourceFile"
EXPENSE = "rapadura.collections_ceap.v1.Expense"


class RecordingStorage(FileStorage):
    """FileStorage that remembers the order of writes."""

    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.writes: list[str] = []

    def write(self, key: str, data: bytes) -> None:
        self.writes.append(key)
        super().write(key, data)

    def put_if_absent(self, key: str, data: bytes) -> bool:
        self.writes.append(key)
        return super().put_if_absent(key, data)


def _source_files(rows: int) -> pa.Table:
    return pa.Table.from_pylist(
        [
            {
                "year": 2023 + i,
                "source_url": f"http://fixture/Ano-{2023 + i}.csv.zip",
                "raw_key": f"rapadura-raw/ceap/{i:064x}.csv",
                "sha256": f"{i:064x}",
                "size_bytes": 100 + i,
                "row_count": 7,
                "fetched_at": "2026-12-18T03:00:00Z",
                "first_seen_run_id": "20261218T030000Z-a1b2",
                "content_sha256": "0" * 64,
            }
            for i in range(rows)
        ],
        schema=arrow_schema(SOURCE_FILE),
    )


def _writer(storage: FileStorage, clock: Callable[[], datetime], hex_source: Callable[[int], str]) -> PackageWriter:
    return PackageWriter(
        storage=storage,
        producer="ingestion",
        dataset="collections_ceap",
        producer_version="0.1.0",
        run_id=new_run_id(clock, hex_source),
        started_at=clock(),
    )


def test_commit_writes_parquet_then_manifest_then_latest(
    tmp_path: Path, fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]
) -> None:
    # Given a writer over a storage that records the write order
    storage = RecordingStorage(tmp_path)
    writer = _writer(storage, fixed_clock, hex_source)

    # When two tables are written and the run is committed
    writer.write_table(SOURCE_FILE, _source_files(4))
    writer.write_table(EXPENSE, pa.Table.from_pylist([], schema=arrow_schema(EXPENSE)))
    writer.commit(finished_at=datetime(2026, 12, 18, 3, 5, tzinfo=UTC))

    # Then the Parquet files come first, the manifest next and _LATEST last
    run = f"ingestion/collections_ceap/v1/{writer.run_id}"
    assert storage.writes == [
        f"{run}/source_files.parquet",
        f"{run}/expenses.parquet",
        f"{run}/_manifest.json",
        "ingestion/collections_ceap/v1/_LATEST",
    ]
    assert storage.read("ingestion/collections_ceap/v1/_LATEST").decode() == writer.run_id


def test_manifest_is_proto3_json_matching_the_stored_files(
    tmp_path: Path, fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]
) -> None:
    storage = FileStorage(tmp_path)
    writer = _writer(storage, fixed_clock, hex_source)
    writer.write_table(SOURCE_FILE, _source_files(4))

    package = writer.commit(finished_at=datetime(2026, 12, 18, 3, 5, tzinfo=UTC))

    stored = storage.read(f"{writer.run_prefix}/_manifest.json")
    manifest = json.loads(stored)
    assert stored.endswith(b"}\n")
    assert manifest["runId"] == writer.run_id
    assert manifest["producer"] == "ingestion"
    assert manifest["producerVersion"] == "0.1.0"
    assert manifest["dataset"] == "collections_ceap"
    assert manifest["schemaVersion"] == 1
    assert manifest["startedAt"] == "2026-12-18T03:00:00Z"
    assert manifest["finishedAt"] == "2026-12-18T03:05:00Z"
    [entry] = manifest["files"]
    parquet = storage.read(f"{writer.run_prefix}/source_files.parquet")
    assert entry == {
        "path": "source_files.parquet",
        "message": SOURCE_FILE,
        "rowCount": "4",  # proto3 JSON writes int64 as a string
        "sizeBytes": str(len(parquet)),
        "sha256": hashlib.sha256(parquet).hexdigest(),
    }
    assert pq.read_table(io.BytesIO(parquet)).num_rows == 4
    assert package.manifest_sha256 == hashlib.sha256(stored).hexdigest()


def test_read_latest_returns_the_committed_run_and_its_tables(
    tmp_path: Path, fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]
) -> None:
    storage = FileStorage(tmp_path)
    writer = _writer(storage, fixed_clock, hex_source)
    writer.write_table(SOURCE_FILE, _source_files(2))
    committed = writer.commit(finished_at=fixed_clock())

    latest = read_latest(storage, "ingestion", "collections_ceap")

    assert latest.run_id == writer.run_id
    assert latest.files == committed.files
    assert latest.manifest_sha256 == committed.manifest_sha256
    table = latest.read_table(SOURCE_FILE)
    assert table.schema.equals(arrow_schema(SOURCE_FILE))
    assert table.column("year").to_pylist() == [2023, 2024]
    with pytest.raises(KeyError, match="Expense"):
        latest.read_table(EXPENSE)


def test_read_latest_without_latest_raises(tmp_path: Path) -> None:
    with pytest.raises(PackageNotFoundError):
        read_latest(FileStorage(tmp_path), "ingestion", "collections_ceap")


def test_writer_refuses_a_table_with_another_schema(
    tmp_path: Path, fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]
) -> None:
    # E01-REQ-10: a nullable column where the contract says non-nullable is a different schema
    storage = FileStorage(tmp_path)
    writer = _writer(storage, fixed_clock, hex_source)
    loose = pa.table({name: _source_files(1).column(name) for name in arrow_schema(SOURCE_FILE).names})

    with pytest.raises(TableSchemaError, match="SourceFile"):
        writer.write_table(SOURCE_FILE, loose)
    assert storage.list("ingestion") == []


def test_writer_refuses_misuse(
    tmp_path: Path, fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]
) -> None:
    writer = _writer(FileStorage(tmp_path), fixed_clock, hex_source)
    with pytest.raises(RuntimeError, match="at least one"):
        writer.commit(finished_at=fixed_clock())
    writer.write_table(SOURCE_FILE, _source_files(1))
    with pytest.raises(ValueError, match="already written"):
        writer.write_table(SOURCE_FILE, _source_files(1))
    writer.commit(finished_at=fixed_clock())
    with pytest.raises(RuntimeError, match="already committed"):
        writer.write_table(EXPENSE, pa.Table.from_pylist([], schema=arrow_schema(EXPENSE)))
    with pytest.raises(RuntimeError, match="already committed"):
        writer.commit(finished_at=fixed_clock())


def test_a_reused_run_id_keeps_the_stored_run(
    tmp_path: Path, fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]
) -> None:
    # E01-REQ-15: two producers that start in the same second may draw the same run id
    storage = FileStorage(tmp_path)
    first = _writer(storage, fixed_clock, hex_source)
    second = PackageWriter(storage, "ingestion", "collections_ceap", "0.1.0", first.run_id, fixed_clock())
    second.write_table(EXPENSE, pa.Table.from_pylist([], schema=arrow_schema(EXPENSE)))
    first.write_table(SOURCE_FILE, _source_files(2))
    first.commit(finished_at=fixed_clock())
    before = {key: storage.read(key) for key in storage.list("")}

    # The same table, and the manifest when the tables differ
    with pytest.raises(RunExistsError, match=r"source_files\.parquet"):
        second.write_table(SOURCE_FILE, _source_files(3))
    with pytest.raises(RunExistsError, match=r"_manifest\.json"):
        second.commit(finished_at=fixed_clock())

    assert {key: storage.read(key) for key in storage.list("")} == before


def test_file_names_are_snake_case_plural() -> None:
    assert file_name_for(EXPENSE) == "expenses.parquet"
    assert file_name_for(SOURCE_FILE) == "source_files.parquet"


def test_raw_put_on_file_keeps_the_first_bytes(tmp_path: Path) -> None:
    # P0-004 on file:// (E01-REQ-02/03)
    storage = FileStorage(tmp_path)
    original, other = b"original", b"other bytes"
    sha = hashlib.sha256(original).hexdigest()

    assert put_raw_if_absent(storage, "ceap", sha, "csv", original) is True
    assert storage.put_if_absent(raw_key("ceap", sha, "csv"), other) is False

    assert storage.read(f"rapadura-raw/ceap/{sha}.csv") == original


def test_raw_put_refuses_a_wrong_hash_and_bad_key_parts(tmp_path: Path) -> None:
    storage = FileStorage(tmp_path)
    with pytest.raises(ValueError, match="sha256 does not match"):
        put_raw_if_absent(storage, "ceap", "0" * 64, "csv", b"data")
    with pytest.raises(ValueError, match="invalid raw key"):
        raw_key("../ceap", "0" * 64, "csv")


def test_inputs_preserve_the_original_manifest_bytes_hash(
    tmp_path: Path, fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]
) -> None:
    storage = FileStorage(tmp_path)
    collection = _writer(storage, fixed_clock, hex_source)
    collection.write_table(SOURCE_FILE, _source_files(1))
    assert collection.commit(fixed_clock()).manifest["inputs"] == []

    # The same proto3 JSON can have multiple serializations.
    key = f"{collection.run_prefix}/_manifest.json"
    original = b"  " + storage.read(key)
    storage.write(key, original)
    pinned = read_latest(storage, "ingestion", "collections_ceap")
    writer = PackageWriter(
        storage,
        "intelligence",
        "publication",
        "0.1.0",
        new_run_id(fixed_clock, hex_source),
        fixed_clock(),
        inputs=(pinned,),
    )
    politician = "rapadura.publication.v1.Politician"
    writer.write_table(politician, pa.Table.from_pylist([], schema=arrow_schema(politician)))
    writer.commit(fixed_clock())

    assert read_latest(storage, "intelligence", "publication").manifest["inputs"] == [
        {
            "producer": "ingestion",
            "dataset": "collections_ceap",
            "runId": collection.run_id,
            "manifestSha256": hashlib.sha256(original).hexdigest(),
        }
    ]
