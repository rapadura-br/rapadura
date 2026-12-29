"""P0-001 and P1-002: pin once, validate before comparison, and recover through the pointer alone."""

import hashlib
import io
import json
import subprocess
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, call

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from rapadura_contracts.package import Package, PackageNotFoundError, PackageWriter, new_run_id, read_latest
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import FileStorage, S3Storage, Storage

from rapadura_intelligence import build, job

from .test_publication import INDICIO, POLITICIAN, inspect_publication

pytestmark = [pytest.mark.integration, pytest.mark.p0]

OUTPUT = "intelligence/publication/v1"
LATEST = f"{OUTPUT}/_LATEST"
VALID = "00000000191"
INVALID = "00000000190"
Collection = Callable[[str], Package]
Job = Callable[[], int]


def snapshot(store: Storage) -> dict[str, bytes]:
    return {key: store.read(key) for key in store.list(OUTPUT)}


def seed_publication(
    store: Storage, fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str], *inputs: Package
) -> Package:
    """Seed the previous, empty publication without running dbt for every mutation."""
    writer = PackageWriter(
        store,
        "intelligence",
        "publication",
        job.__version__,
        new_run_id(fixed_clock, hex_source),
        fixed_clock(),
        inputs=inputs,
    )
    for message in (POLITICIAN, INDICIO):
        writer.write_table(message, pa.Table.from_pylist([], schema=arrow_schema(message)))
    return writer.commit(fixed_clock())


@pytest.fixture
def previous(
    store: Storage, collection: Collection, fixed_clock: Callable[[], datetime], hex_source: Callable[[int], str]
) -> Package:
    return seed_publication(store, fixed_clock, hex_source, collection(VALID))


@pytest.fixture
def no_build(monkeypatch: pytest.MonkeyPatch) -> Mock:
    rebuild = Mock(side_effect=AssertionError("unexpected dbt build"))
    monkeypatch.setattr(build, "rebuild", rebuild)
    return rebuild


@pytest.mark.p1
def test_pin_replay_and_replace(
    store: Storage, collection: Collection, run_job: Job, observer: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert run_job() == 1
    assert snapshot(store) == {}
    observer.write.assert_not_called()
    observer.put_if_absent.assert_not_called()
    a = collection(INVALID)
    key = f"{a.prefix}/{a.run_id}/_manifest.json"
    original = b"  " + store.read(key)
    store.write(key, original)
    b = collection(VALID)
    pointer = f"{a.prefix}/_LATEST"
    store.write(pointer, a.run_id.encode())

    def advance(key: str) -> bytes:
        data = store.read(key)
        if key == pointer:
            store.write(pointer, b.run_id.encode())
        return data

    observer.reset_mock()
    observer.read.side_effect = advance
    assert run_job() == 0
    assert observer.read.call_args_list.count(call(pointer)) == 1
    first, _, findings = inspect_publication(store)
    assert len(findings) == 1
    saved = snapshot(store)
    assert json.loads(saved[f"{OUTPUT}/{first}/_manifest.json"])["inputs"] == [
        {
            "producer": "ingestion",
            "dataset": "collections_ceap",
            "runId": a.run_id,
            "manifestSha256": hashlib.sha256(original).hexdigest(),
        }
    ]

    observer.read.side_effect = None
    store.write(pointer, a.run_id.encode())
    observer.reset_mock()
    with monkeypatch.context() as patch:
        rebuild = Mock()
        patch.setattr(build, "rebuild", rebuild)
        assert run_job() == 0
        rebuild.assert_not_called()
    observer.write.assert_not_called()
    observer.put_if_absent.assert_not_called()
    assert snapshot(store) == saved

    store.write(pointer, b.run_id.encode())
    assert run_job() == 0
    second, politicians, findings = inspect_publication(store)
    assert first != second
    assert len(politicians) == 1
    assert findings == []
    latest = read_latest(store, "intelligence", "publication")
    assert latest.manifest["inputs"][0]["runId"] == b.run_id
    assert all(store.read(key) == data for key, data in saved.items() if key != LATEST)


def remove(store: Storage, key: str) -> None:
    if isinstance(store, FileStorage):
        (store.root / key).unlink()
    else:
        assert isinstance(store, S3Storage)
        store.client.delete_object(Bucket=store.bucket, Key=key)


def replace_table(package: Package, name: str, table: pa.Table) -> None:
    run = f"{package.prefix}/{package.run_id}"
    store = package.storage
    manifest = json.loads(store.read(f"{run}/_manifest.json"))
    entry = next(file for file in manifest["files"] if file["path"] == name)
    buffer = io.BytesIO()
    pq.write_table(table, buffer)
    data = buffer.getvalue()
    entry.update(sha256=hashlib.sha256(data).hexdigest(), sizeBytes=str(len(data)), rowCount=str(table.num_rows))
    store.write(f"{run}/{name}", data)
    store.write(f"{run}/_manifest.json", json.dumps(manifest).encode())


@pytest.mark.parametrize("source", ["collection", "reviews"])
@pytest.mark.parametrize("malformed", ["20261218T030000Z-zzzz", "20260229T030000Z-a1b2"])
def test_malformed_run_id_is_refused_before_first_publication(
    store: Storage,
    collection: Collection,
    reviews: Callable[..., Package],
    run_job: Job,
    observer: Mock,
    no_build: Mock,
    source: str,
    malformed: str,
) -> None:
    package = collection(INVALID)
    if source == "reviews":
        package = reviews()
    original = f"{package.prefix}/{package.run_id}"
    run = f"{package.prefix}/{malformed}"
    for entry in package.files:
        store.write(f"{run}/{entry.path}", store.read(f"{original}/{entry.path}"))
    manifest = json.loads(store.read(f"{original}/_manifest.json"))
    store.write(f"{run}/_manifest.json", json.dumps(manifest | {"runId": malformed}).encode())
    store.write(f"{package.prefix}/_LATEST", malformed.encode())

    assert run_job() == 1
    assert call(LATEST) not in observer.read.call_args_list
    no_build.assert_not_called()
    observer.write.assert_not_called()
    observer.put_if_absent.assert_not_called()
    assert snapshot(store) == {}


@pytest.mark.parametrize(
    "change",
    [
        "manifest",
        "producer",
        "dataset",
        "schemaVersion",
        "runId",
        "message",
        "duplicate",
        "digest",
        "missing expenses",
        "missing source_files",
        "omitted expenses",
        "omitted source_files",
        "schema expenses",
        "schema source_files",
        "hash expenses",
        "hash source_files",
    ],
)
def test_damaged_replay(
    store: Storage, previous: Package, run_job: Job, change: str, observer: Mock, no_build: Mock
) -> None:
    package = read_latest(store, "ingestion", "collections_ceap")
    run = f"{package.prefix}/{package.run_id}"
    key = f"{run}/_manifest.json"
    manifest = json.loads(store.read(key))
    action, _, table = change.partition(" ")
    name = f"{table}.parquet"
    if action == "manifest":
        remove(store, key)
    elif action == "missing":
        remove(store, f"{run}/{name}")
    elif action == "hash":
        store.write(f"{run}/{name}", b"changed")
    elif action == "schema":
        message = next(file.message for file in package.files if file.path == name)
        replace_table(package, name, package.read_table(message).drop(["year"]))
    elif action == "digest":
        store.write(key, b" " + store.read(key))
    else:
        files = manifest["files"]
        if action == "omitted":
            manifest["files"] = [file for file in files if file["path"] != name]
        elif action == "message":
            files[0]["message"] = files[1]["message"]
        elif action == "duplicate":
            files.append(files[0])
        else:
            manifest[action] = 2 if action == "schemaVersion" else "another"
        store.write(key, json.dumps(manifest).encode())

    saved = snapshot(store)
    assert saved[LATEST] == previous.run_id.encode()
    assert run_job() == 1
    assert (call(LATEST) in observer.read.call_args_list) == (action == "digest")
    no_build.assert_not_called()
    observer.write.assert_not_called()
    observer.put_if_absent.assert_not_called()
    assert snapshot(store) == saved


@pytest.mark.parametrize("change", ["manifest", "input", "omitted", "hash"])
def test_corrupt_destination_is_not_a_first_run(
    store: Storage, previous: Package, collection: Collection, run_job: Job, change: str, no_build: Mock, observer: Mock
) -> None:
    collection(INVALID)
    run = f"{OUTPUT}/{previous.run_id}"
    key = f"{run}/_manifest.json"
    if change == "manifest":
        remove(store, key)
    elif change == "hash":
        store.write(f"{run}/indicios.parquet", b"changed")
    else:
        manifest = json.loads(store.read(key))
        manifest["inputs" if change == "input" else "files"].pop()
        store.write(key, json.dumps(manifest).encode())

    saved = snapshot(store)
    assert run_job() == 1
    no_build.assert_not_called()
    observer.write.assert_not_called()
    observer.put_if_absent.assert_not_called()
    assert snapshot(store) == saved


@pytest.mark.parametrize("failure", ["dbt", "_manifest.json", "_LATEST"])
@pytest.mark.parametrize("update", [False, True], ids=["first", "update"])
@pytest.mark.p1
def test_failed_run_is_invisible(
    request: pytest.FixtureRequest,
    store: Storage,
    run_job: Job,
    collection: Collection,
    observer: Mock,
    project: Path,
    failure: str,
    update: bool,
    fixed_clock: Callable[[], datetime],
    hex_source: Callable[[int], str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    if update:
        request.getfixturevalue("previous")
    saved = snapshot(store)
    pending = collection(INVALID)

    def fail_manifest(key: str, data: bytes) -> bool:
        if key.endswith("/_manifest.json"):
            raise OSError("manifest unavailable")
        return store.put_if_absent(key, data)

    if failure == "dbt":
        (project / "tests/fail.sql").write_text(
            "select supplier_document from {{ source('collections_ceap', 'expenses') }}"
        )
    elif failure == "_manifest.json":
        observer.put_if_absent.side_effect = fail_manifest
    else:
        observer.write.side_effect = OSError("pointer unavailable")

    assert run_job() == 1
    logs = capsys.readouterr()
    assert INVALID not in logs.out
    assert not logs.err
    event = json.loads(logs.out.splitlines()[-1])
    assert event["stage"] == ("build" if failure == "dbt" else "publish")
    if update:
        assert read_latest(store, "intelligence", "publication").run_id == saved[LATEST].decode()
    else:
        with pytest.raises(PackageNotFoundError):
            read_latest(store, "intelligence", "publication")

    after = snapshot(store)
    assert saved.items() <= after.items()
    if failure == "dbt":
        assert after == saved
        return

    partial = f"{OUTPUT}/{event['run_id']}"
    expected = {f"{partial}/politicians.parquet", f"{partial}/indicios.parquet"}
    if failure == "_LATEST":
        expected.add(f"{partial}/_manifest.json")
    assert after.keys() - saved.keys() == expected

    # A fresh interpreter must recover from storage alone, with the same deterministic test sources.
    retry = """
import sys
from datetime import datetime
from rapadura_intelligence.job import main

now = datetime.fromisoformat(sys.argv[1])
sys.exit(main(clock=lambda: now, hex_source=lambda size: sys.argv[2][:size]))
"""
    suffix = hex_source(4)
    subprocess.run(  # noqa: S603 - fixed interpreter and script, arguments from deterministic fixtures
        [sys.executable, "-c", retry, fixed_clock().isoformat(), suffix], check=True
    )
    recovered, _, findings = inspect_publication(store)
    assert recovered == new_run_id(fixed_clock, lambda size: suffix[:size])
    assert recovered != event["run_id"]
    assert len(findings) == 1
    current = snapshot(store)
    assert json.loads(current[f"{OUTPUT}/{recovered}/_manifest.json"])["inputs"][0]["runId"] == pending.run_id
    assert all(current[key] == data for key, data in after.items() if key != LATEST)


@pytest.mark.parametrize("flaw", ["orphan", "dataset", "politician", "duplicate_expense", "duplicate_file", "no_file"])
def test_unverifiable_evidence_aborts_publication(
    store: Storage,
    previous: Package,
    collection: Collection,
    run_job: Job,
    project: Path,
    flaw: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    pending = collection(INVALID)
    if flaw == "duplicate_expense":
        expenses = pending.read_table(build.EXPENSE)
        rows = expenses.to_pylist()
        # The second expense cannot generate a finding, but makes the first reference ambiguous.
        rows[1].update(record_key=rows[0]["record_key"], deputy_registration_id="008", supplier_document=VALID)
        replace_table(pending, "expenses.parquet", pa.Table.from_pylist(rows, schema=expenses.schema))
    elif flaw in {"duplicate_file", "no_file"}:
        files = pending.read_table(build.SOURCE_FILE)
        changed = pa.concat_tables([files, files]) if flaw == "duplicate_file" else files.slice(0, 0)
        replace_table(pending, "source_files.parquet", changed)
    else:
        # Append a bad second reference so validating only the first one cannot pass.
        replacements = {
            "orphan": "list_append(evidence, struct_update(evidence[1], record_key := 'unknown')) as evidence",
            "dataset": "list_append(evidence, struct_update(evidence[1], dataset := 'unknown')) as evidence",
            "politician": "'camara:008' as politician_id",
        }
        model = project / "models/refined/indicios.sql"
        sql = model.read_text()
        assert "grounded.* exclude (link)," in sql
        model.write_text(sql.replace("exclude (link),", f"exclude (link) replace ({replacements[flaw]}),"))

    original = build.rebuild
    failures = []

    def record_failures(package: Package, database: Path, *others: object) -> None:
        try:
            original(package, database, *others)
        except subprocess.CalledProcessError:
            results = json.loads((database.parent / "target/run_results.json").read_bytes())["results"]
            failures.extend(row["unique_id"] for row in results if row["status"] == "fail")
            raise

    monkeypatch.setattr(build, "rebuild", record_failures)
    saved = snapshot(store)
    assert run_job() == 1
    expected = {"test.rapadura_intelligence.evidence_origin"}
    if flaw == "politician":
        expected.add("test.rapadura_intelligence.publication")
    assert set(failures) == expected
    logs = capsys.readouterr()
    assert INVALID not in logs.out
    assert not logs.err
    assert json.loads(logs.out.splitlines()[-1])["stage"] == "build"
    assert snapshot(store) == saved
    assert read_latest(store, "intelligence", "publication").run_id == previous.run_id


@pytest.mark.parametrize("document", [INVALID, VALID])
def test_new_rule_publishes_again_from_the_same_collection(
    store: Storage,
    collection: Collection,
    run_job: Job,
    rule_version: Callable[[int], None],
    document: str,
    observer: Mock,
) -> None:
    collection(document)
    rule_version(1)
    assert run_job() == 0
    first, _, before = inspect_publication(store)
    rule_version(2)
    assert run_job() == 0
    second, _, after = inspect_publication(store)
    assert first != second
    assert len(before) == len(after) == int(document == INVALID)
    assert after == [(*row[:3], 2, *row[4:]) for row in before]
    assert read_latest(store, "intelligence", "publication").manifest["producerVersion"] == "1.0.2"

    observer.reset_mock()
    assert run_job() == 0
    observer.write.assert_not_called()
    observer.put_if_absent.assert_not_called()


@pytest.mark.parametrize("inside_evidence", [False, True])
def test_an_added_optional_field_does_not_stop_the_replay(
    store: Storage, previous: Package, run_job: Job, monkeypatch: pytest.MonkeyPatch, inside_evidence: bool
) -> None:
    # AD-14, AD-36: a publication that differs by an optional field stays readable
    before = snapshot(store)
    schema = arrow_schema(INDICIO)
    added = pa.field("added_later", pa.string(), nullable=True)
    if inside_evidence:
        index = schema.get_field_index("evidence")
        item = schema.field(index).type.value_field
        wider = item.with_type(pa.struct([*item.type, added]))
        schema = schema.set(index, schema.field(index).with_type(pa.list_(wider)))
    else:
        schema = schema.append(added)
    replace_table(previous, "indicios.parquet", pa.Table.from_pylist([], schema=schema))
    changed = snapshot(store)
    assert changed != before
    with monkeypatch.context() as patch:
        rebuild = Mock()
        patch.setattr(build, "rebuild", rebuild)
        assert run_job() == 0
        rebuild.assert_not_called()
    assert snapshot(store) == changed


def test_access_denied_is_not_a_missing_snapshot(
    store: Storage, collection: Collection, run_job: Job, observer: Mock, no_build: Mock
) -> None:
    collection(INVALID)

    def deny_reviews(key: str) -> bytes:
        if key == "web/review_decisions/v1/_LATEST":
            raise PermissionError
        return store.read(key)

    observer.read.side_effect = deny_reviews
    assert run_job() == 1
    assert snapshot(store) == {}
    observer.write.assert_not_called()
    observer.put_if_absent.assert_not_called()
    no_build.assert_not_called()


@pytest.mark.parametrize(
    "damage",
    [
        "pointer",
        "manifest",
        "file",
        "hash",
        "digest",
        "collection digest",
        "duplicate input",
        "invalid input run",
        "invalid input digest",
        "missing collection",
    ],
)
def test_damaged_review_or_lineage_blocks_new_code(
    store: Storage,
    collection: Collection,
    reviews: Callable[..., Package],
    fixed_clock: Callable[[], datetime],
    hex_source: Callable[[int], str],
    run_job: Job,
    observer: Mock,
    no_build: Mock,
    monkeypatch: pytest.MonkeyPatch,
    damage: str,
) -> None:
    source = collection(VALID)
    decisions = reviews()
    previous = seed_publication(store, fixed_clock, hex_source, source, decisions)
    monkeypatch.setattr(job, "__version__", "new-release")
    run = f"{decisions.prefix}/{decisions.run_id}"
    key = f"{run}/_manifest.json"
    file = f"{run}/review_decisions.parquet"
    if damage == "pointer":
        remove(store, f"{decisions.prefix}/_LATEST")
    elif damage == "manifest":
        remove(store, key)
    elif damage == "file":
        remove(store, file)
    elif damage == "hash":
        store.write(file, b"changed")
    elif damage in {"digest", "collection digest"}:
        # Changing one input must never hide tampering with the other.
        if damage == "digest":
            collection(INVALID)
        else:
            reviews()
            key = f"{source.prefix}/{source.run_id}/_manifest.json"
        store.write(key, b" " + store.read(key))
    else:
        key = f"{previous.prefix}/{previous.run_id}/_manifest.json"
        manifest = json.loads(store.read(key))
        inputs = manifest["inputs"]
        if damage == "duplicate input":
            inputs.append(inputs[1])
        elif damage == "invalid input run":
            inputs[1]["runId"] = "invalid"
        elif damage == "invalid input digest":
            inputs[1]["manifestSha256"] = "invalid"
            reviews()
        else:
            inputs.pop(0)
        store.write(key, json.dumps(manifest).encode())

    saved = snapshot(store)
    assert run_job() == 1
    no_build.assert_not_called()
    observer.write.assert_not_called()
    observer.put_if_absent.assert_not_called()
    assert snapshot(store) == saved


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("producer", "bad"),
        ("schemaVersion", 2),
        ("inputs", "unexpected"),
        ("files", "extra"),
        ("producerVersion", None),
        ("producerVersion", "  "),
        ("startedAt", None),
        ("startedAt", "2026-02-29T03:00:00Z"),
        ("startedAt", "2026-12-18T03:00:00+00:00"),
        ("finishedAt", None),
        ("finishedAt", "2026-12-18T25:00:00Z"),
        ("finishedAt", "2026-12-18T03:00:00"),
    ],
)
def test_invalid_new_review_manifest(
    store: Storage,
    previous: Package,
    reviews: Callable[..., Package],
    run_job: Job,
    no_build: Mock,
    field: str,
    value: object,
) -> None:
    decisions = reviews()
    run = f"{decisions.prefix}/{decisions.run_id}"
    key = f"{run}/_manifest.json"
    manifest = json.loads(store.read(key))
    if field == "inputs":
        manifest[field] = previous.manifest["inputs"]
    elif field == "files":
        extra = previous.manifest["files"][0]
        path = extra["path"]
        store.write(f"{run}/{path}", store.read(f"{previous.prefix}/{previous.run_id}/{path}"))
        manifest[field].append(extra)
    elif value is None:
        manifest.pop(field)
    else:
        manifest[field] = value
    store.write(key, json.dumps(manifest).encode())

    saved = snapshot(store)
    assert run_job() == 1
    no_build.assert_not_called()
    assert snapshot(store) == saved


@pytest.mark.parametrize("damage", ["missing", "int64", "nullable"])
def test_invalid_new_review_columns(
    store: Storage, previous: Package, reviews: Callable[..., Package], run_job: Job, damage: str
) -> None:
    decisions = reviews()
    schema = arrow_schema("rapadura.review_decisions.v1.ReviewDecision")
    if damage == "missing":
        schema = schema.remove(schema.get_field_index("decided_at"))
    else:
        field = schema.field("rule_version")
        changed = field.with_type(pa.int64()) if damage == "int64" else field.with_nullable(True)
        schema = schema.set(schema.get_field_index(field.name), changed)
    replace_table(decisions, "review_decisions.parquet", schema.empty_table())

    saved = snapshot(store)
    assert saved[LATEST] == previous.run_id.encode()
    assert run_job() == 1
    assert snapshot(store) == saved


def test_optional_review_column_is_ignored(
    store: Storage, collection: Collection, reviews: Callable[..., Package], run_job: Job
) -> None:
    collection(INVALID)
    decisions = reviews()
    schema = arrow_schema("rapadura.review_decisions.v1.ReviewDecision").append(pa.field("added_later", pa.string()))
    replace_table(decisions, "review_decisions.parquet", schema.empty_table())
    key = f"{decisions.prefix}/{decisions.run_id}/_manifest.json"
    manifest = json.loads(store.read(key))
    manifest["finishedAt"] = "2026-12-18T03:00:00.123Z"
    store.write(key, json.dumps(manifest).encode())

    assert run_job() == 0
    _, _, findings = inspect_publication(store, decisions)
    assert len(findings) == 1
