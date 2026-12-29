"""D2: rebuild from one complete review snapshot, preserving the evidence and stable id."""

from collections.abc import Callable
from unittest.mock import Mock, call

import pyarrow as pa
import pytest
from rapadura_contracts.package import Package
from rapadura_contracts.storage import Storage

from .test_publication import inspect_publication
from .test_replay import INVALID, LATEST, VALID, Collection, Job, replace_table, snapshot

pytestmark = [pytest.mark.integration, pytest.mark.p1]

FINDING = "df4d13381b82b69ad328f7d50b324cc4f35cbc6f23ef22cd4b5060118d175bb5"
CONFIRMED = {"indicio_id": FINDING}
DISCARDED = {**CONFIRMED, "decision": "REVIEW_DECISION_DISCARDED"}
OTHER = {"indicio_id": "a" * 64}
POINTER = "web/review_decisions/v1/_LATEST"
Reviews = Callable[..., Package]


@pytest.mark.p0
def test_review_history(
    store: Storage, collection: Collection, reviews: Reviews, run_job: Job, rule_version: Callable[[int], None]
) -> None:
    collection(INVALID)
    rule_version(1)
    assert run_job() == 0
    first, _, [original] = inspect_publication(store)
    assert original[0] == FINDING
    publications = {first}

    def check(source: Package, version: int, pending: bool) -> None:
        assert run_job() == 0
        run, _, findings = inspect_publication(store, source)
        assert run not in publications
        publications.add(run)
        assert findings == [(*original[:3], version, *original[4:7], pending, *original[8:])]

    confirmed = reviews({**CONFIRMED, "decided_at": "2026-12-18T03:00:00.123Z"})
    check(confirmed, 1, False)
    rule_version(2)
    check(confirmed, 2, True)
    discarded = reviews({**DISCARDED, "rule_version": 2})
    check(discarded, 2, False)
    rule_version(3)
    check(discarded, 3, True)
    check(reviews(OTHER), 3, False)
    check(reviews(DISCARDED, OTHER), 3, True)
    check(reviews(), 3, False)


def test_first_empty_snapshot_is_pinned_and_replayed(
    store: Storage,
    collection: Collection,
    reviews: Reviews,
    run_job: Job,
    observer: Mock,
    rule_version: Callable[[int], None],
) -> None:
    collection(INVALID)
    rule_version(2)
    assert run_job() == 0
    first, _, original = inspect_publication(store)
    assert [(row[0], row[7]) for row in original] == [(FINDING, False)]
    previous = snapshot(store)
    empty = reviews()
    key = f"{empty.prefix}/{empty.run_id}/_manifest.json"
    store.write(key, b" " + store.read(key))
    later = reviews(CONFIRMED)
    store.write(POINTER, empty.run_id.encode())

    def advance(key: str) -> bytes:
        data = store.read(key)
        if key == POINTER:
            store.write(POINTER, later.run_id.encode())
        return data

    observer.reset_mock()
    observer.read.side_effect = advance
    assert run_job() == 0
    assert observer.read.call_args_list.count(call(POINTER)) == 1
    second, _, findings = inspect_publication(store, empty)
    assert first != second
    assert findings == original
    saved = snapshot(store)
    assert all(saved[key] == value for key, value in previous.items() if key != LATEST)
    assert sum(key.endswith("/_manifest.json") for key in saved) == 2

    observer.read.side_effect = None
    store.write(POINTER, empty.run_id.encode())
    observer.reset_mock()
    assert run_job() == 0
    observer.write.assert_not_called()
    observer.put_if_absent.assert_not_called()
    assert snapshot(store) == saved


@pytest.mark.parametrize(
    "rows",
    [
        [CONFIRMED, CONFIRMED],
        [OTHER, {**OTHER, "decision": "REVIEW_DECISION_DISCARDED"}],
        [{**CONFIRMED, "rule_version": 0}],
        [{**CONFIRMED, "rule_version": 2}],
        [{"indicio_id": "A" * 64}],
        [{"indicio_id": "a" * 63}],
        [{**CONFIRMED, "decision": "REVIEW_DECISION_UNSPECIFIED"}],
        [{**CONFIRMED, "decision": "unknown"}],
        [{**CONFIRMED, "decided_at": "2026-02-29T03:00:00Z"}],
        [{**CONFIRMED, "decided_at": "2026-12-18T03:00:00+00:00"}],
    ],
)
def test_invalid_snapshot_is_rejected_in_full(
    store: Storage,
    collection: Collection,
    reviews: Reviews,
    run_job: Job,
    rows: list[dict],
    observer: Mock,
    rule_version: Callable[[int], None],
) -> None:
    collection(INVALID)
    rule_version(1)
    reviews(*rows)
    assert run_job() == 1
    observer.write.assert_not_called()
    observer.put_if_absent.assert_not_called()
    assert snapshot(store) == {}


def test_future_version_without_findings(
    store: Storage, collection: Collection, reviews: Reviews, run_job: Job, rule_version: Callable[[int], None]
) -> None:
    collection(VALID)
    rule_version(1)
    assert run_job() == 0
    before = snapshot(store)
    reviews({**OTHER, "rule_version": 2})
    assert run_job() == 1
    assert snapshot(store) == before


def test_only_the_stale_finding_needs_review(
    store: Storage, collection: Collection, reviews: Reviews, run_job: Job, rule_version: Callable[[int], None]
) -> None:
    source = collection(INVALID)
    expenses = source.read_table("rapadura.collections_ceap.v1.Expense")
    rows = expenses.to_pylist()
    rows[1]["deputy_registration_id"] = "008"
    replace_table(source, "expenses.parquet", pa.Table.from_pylist(rows, schema=expenses.schema))
    rule_version(2)
    assert run_job() == 0
    _, _, original = inspect_publication(store)
    [other_id] = [row[0] for row in original if row[1] == "camara:008"]
    decisions = reviews(CONFIRMED, {"indicio_id": other_id, "rule_version": 2})
    assert run_job() == 0
    _, _, findings = inspect_publication(store, decisions)
    assert sorted((row[1], row[7]) for row in findings) == [("camara:007", True), ("camara:008", False)]


def test_duplicate_unmatched_id_invalidates_matching_decision(
    store: Storage, collection: Collection, reviews: Reviews, run_job: Job, rule_version: Callable[[int], None]
) -> None:
    collection(INVALID)
    rule_version(2)
    assert run_job() == 0
    before = snapshot(store)
    reviews(CONFIRMED, OTHER, {**OTHER, "rule_version": 2})
    assert run_job() == 1
    assert snapshot(store) == before


@pytest.mark.parametrize("document", [VALID, INVALID])
def test_nonpositive_rule_version_without_decisions(
    store: Storage, collection: Collection, run_job: Job, rule_version: Callable[[int], None], document: str
) -> None:
    collection(document)
    rule_version(0)
    assert run_job() == 1
    assert snapshot(store) == {}
