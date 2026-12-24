"""P0-001 (reader side), E01-REQ-11 to REQ-13: what `read_latest` resolves and what it refuses."""

import hashlib
import io
import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from rapadura_contracts.package import PackageIntegrityError, PackageWriter, _schema_fits, read_latest
from rapadura_contracts.storage import FileStorage
from rapadura_testing import sample_packages
from rapadura_testing.sample_packages import DATASET, MESSAGE, PRODUCER

pytestmark = [pytest.mark.integration, pytest.mark.p0]

PREFIX = "ingestion/collections_ceap/v1"
OLDER = "20261218T030000Z-a1b2"
NEWER = "20261219T030000Z-c3d4"


class LatestWriteFails(FileStorage):
    """A producer that dies between `_manifest.json` and `_LATEST`."""

    def write(self, key: str, data: bytes) -> None:
        if key.endswith("/_LATEST"):
            raise OSError("connection lost")
        super().write(key, data)


@pytest.mark.parametrize(
    ("case", "run_id", "rows"),
    [("valid", NEWER, 3), ("run-without-manifest", OLDER, 2), ("failed-before-latest", OLDER, 2)],
)
def test_the_run_in_latest_is_resolved(sample_packages_dir: Path, case: str, run_id: str, rows: int) -> None:
    package = read_latest(FileStorage(sample_packages_dir / case), PRODUCER, DATASET)

    assert package.run_id == run_id
    assert package.read_table(MESSAGE).num_rows == rows
    expected = json.loads((sample_packages_dir / "expected.json").read_text())[case]
    assert expected == {"runId": package.run_id, "manifestSha256": package.manifest_sha256}


@pytest.mark.parametrize(
    ("case", "message"),
    [("bad-hash", f"source_files.parquet in run {NEWER}"), ("latest-without-manifest", f"{NEWER}.*_manifest.json")],
)
def test_a_damaged_latest_run_is_refused_without_fallback(sample_packages_dir: Path, case: str, message: str) -> None:
    storage = FileStorage(sample_packages_dir / case)
    assert storage.exists(f"{PREFIX}/{OLDER}/_manifest.json")

    with pytest.raises(PackageIntegrityError, match=message):
        read_latest(storage, PRODUCER, DATASET)
    assert json.loads((sample_packages_dir / "expected.json").read_text())[case] == {"error": "integrity"}


def test_every_sample_has_an_expected_result(sample_packages_dir: Path) -> None:
    expected = json.loads((sample_packages_dir / "expected.json").read_text())
    assert set(expected) == {path.name for path in sample_packages_dir.iterdir() if path.is_dir()}


def test_samples_regenerate_with_the_same_files_and_runs(sample_packages_dir: Path, tmp_path: Path) -> None:
    # Parquet bytes depend on the pyarrow version, so only names, runs and refusals are compared
    sample_packages.build(tmp_path)

    def outline(root: Path) -> tuple[list[str], dict[str, str | None]]:
        expected = json.loads((root / "expected.json").read_text())
        files = [key for key in FileStorage(root).list("") if key != "README.md"]
        return files, {case: result.get("runId") for case, result in expected.items()}

    assert outline(tmp_path) == outline(sample_packages_dir)


def test_a_listed_file_that_is_absent_is_refused(tmp_path: Path) -> None:
    sample_packages.build(tmp_path)
    storage = FileStorage(tmp_path / "valid")
    (storage.root / PREFIX / NEWER / "source_files.parquet").unlink()

    with pytest.raises(PackageIntegrityError, match="is missing"):
        read_latest(storage, PRODUCER, DATASET)


def test_a_file_changed_after_the_run_was_resolved_is_refused(tmp_path: Path) -> None:
    sample_packages.build(tmp_path)
    storage = FileStorage(tmp_path / "valid")
    package = read_latest(storage, PRODUCER, DATASET)
    storage.write(f"{PREFIX}/{NEWER}/source_files.parquet", b"other")

    with pytest.raises(PackageIntegrityError, match="differs"):
        package.read_table(MESSAGE)


def test_a_producer_failure_before_latest_keeps_the_previous_run(
    tmp_path: Path, fixed_clock: Callable[[], datetime]
) -> None:
    # Given a published run
    sample_packages.build(tmp_path)
    storage = FileStorage(tmp_path / "valid")
    table = read_latest(storage, PRODUCER, DATASET).read_table(MESSAGE)

    # When the next producer writes its files and manifest but fails on _LATEST
    writer = PackageWriter(
        LatestWriteFails(storage.root), PRODUCER, DATASET, "0.1.0", "20261220T030000Z-ffff", fixed_clock()
    )
    writer.write_table(MESSAGE, table)
    with pytest.raises(OSError, match="connection lost"):
        writer.commit(finished_at=fixed_clock())

    # Then readers still get the previous run
    assert storage.exists(f"{PREFIX}/20261220T030000Z-ffff/_manifest.json")
    assert read_latest(storage, PRODUCER, DATASET).run_id == NEWER


@pytest.mark.parametrize(
    ("manifest", "message"),
    [
        (b'{"runId": "2026', "not a valid manifest"),
        (b"\xff", "not a valid manifest"),
        (b"{}", "names another run"),
        (f'{{"runId": "{OLDER}"}}'.encode(), "names another run"),
        (f'{{"runId": "{NEWER}"}}'.encode(), "has producer ''"),
        (
            json.dumps({"runId": NEWER, "producer": PRODUCER, "dataset": DATASET, "schemaVersion": 1}).encode(),
            "lists no files",
        ),
    ],
)
def test_a_damaged_manifest_is_refused(tmp_path: Path, manifest: bytes, message: str) -> None:
    sample_packages.build(tmp_path)
    storage = FileStorage(tmp_path / "valid")
    storage.write(f"{PREFIX}/{NEWER}/_manifest.json", manifest)

    with pytest.raises(PackageIntegrityError, match=message):
        read_latest(storage, PRODUCER, DATASET)


@pytest.mark.parametrize(
    ("field", "value"), [("producer", "intelligence"), ("dataset", "collections_other"), ("schemaVersion", 2)]
)
def test_a_manifest_of_another_dataset_is_refused(tmp_path: Path, field: str, value: object) -> None:
    # Files and hashes stay good: only the identity tells that this is another package (AD-15, INV-11)
    sample_packages.build(tmp_path)
    storage = FileStorage(tmp_path / "valid")
    key = f"{PREFIX}/{NEWER}/_manifest.json"
    manifest = json.loads(storage.read(key))
    storage.write(key, json.dumps(manifest | {field: value}).encode())

    with pytest.raises(PackageIntegrityError, match=f"has {field} {value!r}"):
        read_latest(storage, PRODUCER, DATASET)


def test_the_bad_hash_sample_differs_only_in_its_hash(sample_packages_dir: Path) -> None:
    run = sample_packages_dir / "bad-hash" / PREFIX / NEWER
    [entry] = json.loads((run / "_manifest.json").read_text())["files"]
    data = (run / entry["path"]).read_bytes()
    assert len(data) == int(entry["sizeBytes"])
    assert pq.read_metadata(io.BytesIO(data)).num_rows == int(entry["rowCount"])
    assert hashlib.sha256(data).hexdigest() != entry["sha256"]


def test_required_messages_depend_on_the_consumer(sample_packages_dir: Path) -> None:
    storage = FileStorage(sample_packages_dir / "valid")
    expense = "rapadura.collections_ceap.v1.Expense"

    assert read_latest(storage, PRODUCER, DATASET, required_messages=(MESSAGE,)).run_id == NEWER
    with pytest.raises(PackageIntegrityError, match="Expense"):
        read_latest(storage, PRODUCER, DATASET, required_messages=(MESSAGE, expense))


@pytest.mark.parametrize("change", ["duplicate", "renamed", "message", "schema", "invalid", "rowCount", "sizeBytes"])
def test_matching_hash_is_not_enough(tmp_path: Path, change: str) -> None:
    sample_packages.build(tmp_path)
    storage = FileStorage(tmp_path / "valid")
    run = f"{PREFIX}/{NEWER}"
    key = f"{run}/_manifest.json"
    manifest = json.loads(storage.read(key))
    [entry] = manifest["files"]
    data = storage.read(f"{run}/{entry['path']}")
    if change == "duplicate":
        manifest["files"].append(entry)
    elif change == "renamed":
        entry["path"] = "renamed.parquet"
        storage.write(f"{run}/{entry['path']}", data)
    elif change == "message":
        entry["message"] = "rapadura.collections_ceap.v1.Expense"
    elif change in {"schema", "invalid"}:
        buffer = io.BytesIO()
        pq.write_table(pq.read_table(io.BytesIO(data)).drop(["content_sha256"]), buffer)
        data = buffer.getvalue() if change == "schema" else b"not parquet"
        storage.write(f"{run}/{entry['path']}", data)
        entry.update(sha256=hashlib.sha256(data).hexdigest(), sizeBytes=str(len(data)))
    else:
        entry[change] = str(int(entry[change]) + 1)
    storage.write(key, json.dumps(manifest).encode())

    if change == "schema":
        # Ingestion must still be able to migrate pre-AD-30 packages.
        legacy = read_latest(storage, PRODUCER, DATASET)
        assert "content_sha256" not in legacy.read_table(MESSAGE).column_names
    with pytest.raises(PackageIntegrityError):
        read_latest(storage, PRODUCER, DATASET, required_messages=(MESSAGE,))


@pytest.mark.p1
@pytest.mark.parametrize(
    ("actual", "expected", "fits"),
    [
        ([("a", "int64", False)], [("a", "int64", False)], True),
        ([("a", "int64", False)], [("a", "int64", False), ("b", "string", True)], True),
        ([("a", "int64", False), ("b", "string", True)], [("a", "int64", False)], True),
        ([("a", "int64", False)], [("a", "int64", False), ("b", "string", False)], False),
        ([("a", "int64", False), ("b", "string", False)], [("a", "int64", False)], False),
        ([("a", "int32", False)], [("a", "int64", False)], False),
        ([("a", "int64", True)], [("a", "int64", False)], False),
        ([("a", "int64", False)], [("a", "int64", True)], True),
        ([("a", "int64", False), ("a", "int64", False)], [("a", "int64", False)], False),
    ],
)
def test_schemas_fit_when_they_differ_only_by_optional_fields(
    actual: list[tuple[str, str, bool]], expected: list[tuple[str, str, bool]], fits: bool
) -> None:
    def schema(fields: list[tuple[str, str, bool]]) -> pa.Schema:
        return pa.schema([pa.field(name, pa.type_for_alias(kind), nullable=null) for name, kind, null in fields])

    def nested(fields: list[tuple[str, str, bool]]) -> pa.Schema:
        item = pa.field("item", pa.struct(list(schema(fields))), nullable=False)
        return pa.schema([pa.field("rows", pa.list_(item), nullable=False)])

    def stored(value: pa.Schema) -> pa.Schema:
        """The schema as `verify` sees it, after Parquet."""
        buffer = io.BytesIO()
        pq.write_table(value.empty_table(), buffer)
        return pq.read_metadata(buffer).schema.to_arrow_schema()

    assert _schema_fits(stored(schema(actual)), schema(expected)) is fits
    # AD-36: the same rule inside the structs of a repeated message, such as Evidence.
    assert _schema_fits(stored(nested(actual)), nested(expected)) is fits


@pytest.mark.p1
def test_nested_values_keep_their_shape() -> None:
    def schema(kind: pa.DataType) -> pa.Schema:
        return pa.schema([pa.field("rows", kind, nullable=False)])

    struct = pa.struct([pa.field("a", pa.string(), nullable=False)])
    rows = schema(pa.list_(pa.field("item", struct, nullable=False)))

    assert _schema_fits(rows, rows)
    assert not _schema_fits(schema(pa.list_(pa.field("item", struct, nullable=True))), rows)
    assert not _schema_fits(schema(struct), rows)
    assert not _schema_fits(rows, schema(struct))
    assert not _schema_fits(schema(pa.list_(pa.field("item", pa.string(), nullable=False))), rows)
