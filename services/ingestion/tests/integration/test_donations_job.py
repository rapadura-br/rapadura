"""The donations job against a made-up TSE server, after a real CEAP run (INIT-04 S6)."""

import hashlib
import io
import json
import os
import threading
import zipfile
from collections.abc import Callable, Iterator
from datetime import datetime
from http.server import ThreadingHTTPServer

import pytest
from rapadura_contracts.package import read_latest
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import Storage, storage_from_uri

from rapadura_ingestion import fetch
from rapadura_ingestion.__main__ import main
from rapadura_ingestion.donations_job import MESSAGES
from rapadura_ingestion.sources.donations import DONATION_MESSAGE, SOURCE_FILE_MESSAGE
from tests.tse import RangeSite, deputies_file, donation, donations_file, donations_zip

pytestmark = [pytest.mark.integration, pytest.mark.p0]

SECRET = "test-only-" * 4
PREFIX = "ingestion/campaign_donations/v1"
# Deputies of the CEAP fixture: 73604 (SP) and 62881 (CE).
DEPUTIES = {"73604": "Rui Sintético da Silva", "62881": "Danilo Sintético", "1": "Pessoa Fora"}
Events = list[dict[str, object]]
Job = Callable[..., tuple[int, Events]]


def _zip_name(year: int) -> str:
    return f"prestacao_de_contas_eleitorais_candidatos_{year}.zip"


def _publish(site: RangeSite, year: int, *lines: dict[str, str]) -> bytes:
    content = donations_file(*(line | {"AA_ELEICAO": str(year)} for line in lines))
    site.files[_zip_name(year)] = donations_zip(year, content)
    return content


@pytest.fixture(params=["file", pytest.param("s3", marks=pytest.mark.s3)])
def storage(request: pytest.FixtureRequest) -> Storage:
    if request.param == "s3":
        request.getfixturevalue("s3_storage_uri")
        return storage_from_uri(os.environ["RAPADURA_STORAGE_URI"], request.getfixturevalue("s3_client"))
    return storage_from_uri(os.environ["RAPADURA_STORAGE_URI"])


@pytest.fixture
def tse(monkeypatch: pytest.MonkeyPatch) -> Iterator[RangeSite]:
    site = RangeSite({"deputados.csv": deputies_file(DEPUTIES)})
    _publish(site, 2022, donation(NM_CANDIDATO="DANILO SINTETICO", SG_UF="CE", SQ_RECEITA="8001"))
    _publish(site, 2026, donation(), donation(NM_CANDIDATO="PESSOA FORA", NM_DOADOR_RFB="DOADOR DE FORA"))
    with ThreadingHTTPServer(("127.0.0.1", 0), site.handler()) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base_url = f"http://127.0.0.1:{server.server_address[1]}"
        monkeypatch.setenv("RAPADURA_TSE_BASE_URL", base_url)
        monkeypatch.setenv("RAPADURA_DEPUTIES_URL", f"{base_url}/deputados.csv")
        monkeypatch.setenv("RAPADURA_PERSON_KEY_SECRET", SECRET)
        yield site
        server.shutdown()
        thread.join()


@pytest.fixture
def job(storage: Storage, fixed_clock: Callable[[], datetime], capsys: pytest.CaptureFixture[str]) -> Job:
    def run(name: str = "donations", suffix: str = "aaaa") -> tuple[int, Events]:
        capsys.readouterr()
        code = main([name], clock=fixed_clock, hex_source=lambda _size: suffix, storage=storage)
        return code, [json.loads(line) for line in capsys.readouterr().out.splitlines()]

    return run


@pytest.fixture
def collected(ceap_server: str, job: Job, tse: RangeSite) -> RangeSite:
    """The CEAP package the donations job starts from, and the sources it reads."""
    assert job("ceap")[0] == 0
    return tse


def _rows(storage: Storage, message: str) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = (
        read_latest(storage, "ingestion", "campaign_donations").read_table(message).to_pylist()
    )
    return rows


def test_the_donations_to_the_deputies_become_a_package(collected: RangeSite, storage: Storage, job: Job) -> None:
    original = _publish(collected, 2026, donation(SG_UF="BA"), donation())
    code, events = job()
    assert code == 0, events
    package = read_latest(storage, "ingestion", "campaign_donations", required_messages=MESSAGES)
    for message in MESSAGES:
        assert package.read_table(message).schema.equals(arrow_schema(message))
    assert [entry["dataset"] for entry in package.manifest["inputs"]] == ["collections_ceap"]  # type: ignore[attr-defined]

    older, newer = _rows(storage, DONATION_MESSAGE)
    assert (older["deputy_registration_id"], older["election_year"]) == ("62881", 2022)
    assert (newer["deputy_registration_id"], newer["value_cents"]) == ("73604", 150050)
    sha256 = hashlib.sha256(original).hexdigest()
    assert (newer["source_sha256"], newer["source_line"]) == (sha256, 3)

    deputies, _, source = _rows(storage, SOURCE_FILE_MESSAGE)
    assert (deputies["election_year"], deputies["row_count"], deputies["kept_row_count"]) == (None, 3, 2)
    assert source == {
        "election_year": 2026,
        "source_url": f"{os.environ['RAPADURA_TSE_BASE_URL']}/{_zip_name(2026)}",
        "file_name": "receitas_candidatos_2026_BRASIL.csv",
        "size_bytes": len(original),
        "sha256": sha256,
        "row_count": 2,
        "kept_row_count": 1,
        "fetched_at": "2026-12-18T03:00:00Z",
        "key_id": deputies["key_id"],
    }


def test_names_stay_in_their_column_and_documents_reach_nothing(
    collected: RangeSite, storage: Storage, job: Job
) -> None:
    code, events = job()
    assert code == 0
    package = read_latest(storage, "ingestion", "campaign_donations")
    tables = {message: _rows(storage, message) for message in MESSAGES}
    assert {row.pop("donor_name") for row in tables[DONATION_MESSAGE]} == {"DORA SINTÉTICA"}
    stored = json.dumps([tables, package.manifest, events]).upper()
    for private in ("SINT", "FORA", "DOADOR", "123456", SECRET.upper()):
        assert private not in stored
    assert not [key for key in storage.list("rapadura-raw") if "ceap" not in key]


def test_only_the_needed_part_of_the_zip_is_downloaded(
    collected: RangeSite, job: Job, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fetch, "PART_BYTES", 4096)
    small = collected.files[_zip_name(2026)]
    collected.files[_zip_name(2026)] = _with_padding(small, 1_000_000)
    assert job()[0] == 0
    assert collected.served < 50_000


def _with_padding(archive: bytes, size: int) -> bytes:
    """The same zip after a large first member, stored as is."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(archive)) as source, zipfile.ZipFile(buffer, "w") as target:
        target.writestr(zipfile.ZipInfo("despesas.csv"), bytes(size))
        for info in source.infolist():
            target.writestr(info, source.read(info))
    return buffer.getvalue()


def test_the_same_donations_in_a_new_file_write_nothing(collected: RangeSite, storage: Storage, job: Job) -> None:
    assert job()[0] == 0
    before = storage.list(PREFIX)
    _publish(collected, 2026, donation(SG_UF="BA", DT_GERACAO="29/12/2026"), donation(DT_GERACAO="29/12/2026"))
    code, events = job(suffix="bbbb")
    assert code == 0
    assert "nothing_changed" in [event["event"] for event in events]
    assert storage.list(PREFIX) == before


@pytest.mark.parametrize("change", ["value", "removed", "secret"])
def test_a_changed_donation_writes_another_package(
    collected: RangeSite, storage: Storage, job: Job, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    assert job()[0] == 0
    if change == "value":
        _publish(collected, 2026, donation(VR_RECEITA="10"))
    elif change == "removed":
        _publish(collected, 2026, donation(SG_UF="BA"))
    else:
        monkeypatch.setenv("RAPADURA_PERSON_KEY_SECRET", SECRET[::-1])
    assert job(suffix="bbbb")[0] == 0
    assert storage.read(f"{PREFIX}/_LATEST").endswith(b"bbbb")


def test_a_cut_answer_is_asked_again(collected: RangeSite, job: Job) -> None:
    collected.stalls = 2
    code, events = job()
    assert code == 0
    assert [event["event"] for event in events].count("download_retry") == 2


def test_a_namesake_is_counted_in_the_log(collected: RangeSite, storage: Storage, job: Job) -> None:
    _publish(collected, 2026, donation(), donation(SQ_CANDIDATO="250002", SQ_RECEITA="9002"))
    code, events = job()
    assert code == 0
    parsed = [event for event in events if event["event"] == "source_parsed"]
    assert [(event["matched"], event["ambiguous"]) for event in parsed] == [(1, 0), (0, 1)]
    assert {row["election_year"] for row in _rows(storage, DONATION_MESSAGE)} == {2022}


@pytest.mark.parametrize(
    ("problem", "event"),
    [
        ("missing", "download_failed"),
        ("cut", "download_failed"),
        ("no-ranges", "download_failed"),
        ("changing", "download_failed"),
        ("not-a-zip", "schema_mismatch"),
        ("corrupt", "schema_mismatch"),
        ("no-member", "schema_mismatch"),
        ("format", "schema_mismatch"),
        ("deputies", "schema_mismatch"),
    ],
)
def test_a_broken_source_keeps_the_last_package(
    collected: RangeSite, storage: Storage, job: Job, problem: str, event: str
) -> None:
    assert job()[0] == 0
    before = storage.list(PREFIX)
    _publish(collected, 2026, donation(VR_RECEITA="10"))
    name = _zip_name(2026)
    data = collected.files[name]
    if problem == "missing":
        del collected.files[name]
    elif problem == "cut":
        collected.stalls = 99
    elif problem == "no-ranges":
        collected.ignores_ranges = True
    elif problem == "changing":
        collected.changing = True
    elif problem == "not-a-zip":
        collected.files[name] = b"not a zip"
    elif problem == "corrupt":
        start = data.index(b"_BRASIL.csv") + 20
        collected.files[name] = data[:start] + bytes(8) + data[start + 8 :]
    elif problem == "no-member":
        collected.files[name] = donations_zip(2030, b"")
    elif problem == "format":
        _publish(collected, 2026, donation(VR_RECEITA="muito"))
    else:
        collected.files["deputados.csv"] = deputies_file({"1": "Pessoa Fora"})
    code, events = job(suffix="bbbb")
    assert (code, events[-1]["event"]) == (1, event)
    assert storage.list(PREFIX) == before


def test_without_a_ceap_package_nothing_is_downloaded(job: Job, tse: RangeSite) -> None:
    code, events = job()
    assert (code, events[-1]["event"], tse.served) == (1, "run_failed", 0)


@pytest.mark.parametrize("variable", ["RAPADURA_TSE_BASE_URL", "RAPADURA_DEPUTIES_URL"])
def test_only_http_sources_are_accepted(
    collected: RangeSite, job: Job, monkeypatch: pytest.MonkeyPatch, variable: str
) -> None:
    monkeypatch.setenv(variable, "file:///etc")
    code, events = job()
    assert (code, events[-1]["event"]) == (1, "run_failed")
