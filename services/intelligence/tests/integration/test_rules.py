"""LS-REQ-13 and LS-REQ-14: several rules publish together, each with its own version and identity."""

import json
import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pyarrow as pa
import pytest
from rapadura_contracts.package import Package, read_latest
from rapadura_contracts.storage import Storage, storage_from_uri

from rapadura_intelligence import build

from .test_publication import inspect_publication
from .test_replay import INVALID, Collection, Job, replace_table, snapshot
from .test_review_decisions import FINDING, Reviews

pytestmark = [pytest.mark.integration, pytest.mark.p0]

EXPENSE = "rapadura.collections_ceap.v1.Expense"
FIRST_RULE = "ceap_invalid_supplier_document"
RULES = f"{FIRST_RULE}, ceap_office_staff_supplier"
LISTED = f"rules: [{RULES}]"
# One finding per deputy, over all the expenses. The first expense of each supplier names it.
LINK = """
{% set rule = {'rule_id': 'synthetic_link', 'version': 3, 'severity': 'LOW'} %}
{{ config(meta=rule) }}
with suppliers as (
    select politician_id, supplier_document, list(citation) as citations,
        arg_min(record_key, (citation.issue_date, record_key)) as first_key
    from {{ ref('int_ceap_expenses') }}
    where politician_id is not null
    group by all
)
select
    'DIRECT_ID' as match_basis,
    list(first_key) as identity_keys,
    politician_id,
    '{{ rule.rule_id }}' as rule_id,
    {{ rule.version }} as rule_version,
    '{{ rule.severity }}' as severity,
    flatten(list(citations)) as evidence,
    null as link
from suppliers
group by politician_id
"""


def _add_rule(project: Path, sql: str = LINK, *, listed: str = "synthetic_link") -> None:
    (project / "models/rules/rule_synthetic_link.sql").write_text(sql)
    config = project / "dbt_project.yml"
    text = config.read_text()
    assert LISTED in text
    config.write_text(text.replace(LISTED, f"rules: [{RULES}{', ' + listed if listed else ''}]"))


@pytest.fixture
def spend(collection: Collection) -> Callable[..., Package]:
    """A collection where the deputy has these expenses: letter of the key, date and supplier."""

    def create(*expenses: tuple[str, str, str]) -> Package:
        source = collection(INVALID)
        table = source.read_table(EXPENSE)
        base = table.to_pylist()[0]
        rows = [
            {
                **base,
                "record_key": f"ceap:{letter * 64}:1",
                "source_line": line,
                "issue_date": date,
                "supplier_document": supplier,
            }
            for line, (letter, date, supplier) in enumerate(expenses, start=1)
        ]
        replace_table(source, "expenses.parquet", pa.Table.from_pylist(rows, schema=table.schema))
        return read_latest(storage_from_uri(os.environ["RAPADURA_STORAGE_URI"]), "ingestion", "collections_ceap")

    return create


JANUARY = ("a", "2026-01-10", INVALID)
OTHER_SUPPLIER = ("c", "2026-01-20", "01234567000195")
MARCH = ("b", "2026-03-10", INVALID)


def _findings(store: Storage, reviews: Package | None = None) -> dict[str, list[tuple]]:
    _, _, rows = inspect_publication(store, reviews)
    return {rule: [row for row in rows if row[2] == rule] for rule in (FIRST_RULE, "synthetic_link")}


def test_a_second_rule_publishes_beside_the_first(
    store: Storage, project: Path, spend: Callable[..., Package], run_job: Job
) -> None:
    _add_rule(project)
    spend(JANUARY, OTHER_SUPPLIER)
    assert run_job() == 0
    findings = _findings(store)
    assert [(row[0], row[3]) for row in findings[FIRST_RULE]] == [(FINDING, 2)]
    [link] = findings["synthetic_link"]
    assert (link[1], link[3], link[4], link[6]) == ("camara:007", 3, "LOW", "DIRECT_ID")
    assert {item["record_key"][5] for item in link[5]} == {"a", "c"}


def test_new_evidence_keeps_the_id_and_the_decision_but_a_new_supplier_does_not(
    store: Storage, project: Path, spend: Callable[..., Package], run_job: Job, reviews: Reviews
) -> None:
    _add_rule(project)
    spend(JANUARY)
    assert run_job() == 0
    [original] = _findings(store)["synthetic_link"]
    # The version each reviewer saw: current for one rule, old for the other.
    decided = reviews({"indicio_id": original[0], "rule_version": 3}, {"indicio_id": FINDING, "rule_version": 1})

    spend(JANUARY, MARCH)
    assert run_job() == 0
    findings = _findings(store, decided)
    [grown] = findings["synthetic_link"]
    assert (grown[0], len(grown[5]), grown[7]) == (original[0], 2, False)
    assert {row[0]: row[7] for row in findings[FIRST_RULE]}[FINDING] is True

    spend(JANUARY, MARCH, OTHER_SUPPLIER)
    assert run_job() == 0
    [changed] = _findings(store, decided)["synthetic_link"]
    assert changed[0] != original[0]


def test_a_decision_newer_than_its_own_rule_is_refused(
    store: Storage, project: Path, spend: Callable[..., Package], run_job: Job, reviews: Reviews
) -> None:
    _add_rule(project)
    spend(JANUARY)
    # Version 3 exists, but in the other rule.
    reviews({"indicio_id": FINDING, "rule_version": 3})
    assert run_job() == 1
    assert snapshot(store) == {}


@pytest.mark.parametrize(
    ("old", "new", "listed", "stopped_by"),
    [
        ("", "", "", "rules"),
        ("", "", "synthetic_link, synthetic_link", "rules"),
        ("'rule_id': 'synthetic_link'", "'rule_id': 'another_name'", "synthetic_link", "rules"),
        ("'version': 3", "'version': 0", "synthetic_link", "rules"),
        ("'severity': 'LOW'", "'severity': 'HIGH'", "synthetic_link", "rules"),
        ("{{ rule.version }} as rule_version", "2 as rule_version", "synthetic_link", "publication"),
        ("list(first_key) as identity_keys", "[]::varchar[] as identity_keys", "synthetic_link", "identity"),
        ("list(first_key) as identity_keys", "['elsewhere'] as identity_keys", "synthetic_link", "identity"),
        (
            "list(first_key) as identity_keys",
            "[min(first_key), min(first_key)] as identity_keys",
            "synthetic_link",
            "identity",
        ),
    ],
    ids=["unlisted", "listed-twice", "name", "version", "severity", "row-version", "no-key", "foreign-key", "same-key"],
)
def test_a_badly_declared_rule_stops_the_build(
    project: Path, tmp_path: Path, spend: Callable[..., Package], old: str, new: str, listed: str, stopped_by: str
) -> None:
    assert old in LINK
    _add_rule(project, LINK.replace(old, new) if old else LINK, listed=listed)
    with pytest.raises(subprocess.CalledProcessError):
        build.rebuild(spend(JANUARY), tmp_path / "scratch.duckdb")
    results = json.loads((tmp_path / "target/run_results.json").read_bytes())["results"]
    failed = {result["unique_id"].split(".")[2] for result in results if result["status"] == "fail"}
    assert stopped_by in failed
    assert not [result for result in results if result["status"] == "error"]
