"""The partners job against a made-up Receita share, after a real CEAP run (INIT-04 S1)."""

import hashlib
import json
import os
import tempfile
import threading
import zipfile
from collections.abc import Callable, Iterator
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
from rapadura_contracts.package import read_latest
from rapadura_contracts.schema import arrow_schema
from rapadura_contracts.storage import Storage, storage_from_uri

from rapadura_ingestion.__main__ import main
from rapadura_ingestion.partners_job import MESSAGES
from rapadura_ingestion.person_keys import PersonKeys, normalize_name
from rapadura_ingestion.sources.partners import (
    FILE_NAMES,
    PARTNER_MESSAGE,
    SOURCE_FILE_MESSAGE,
    SUPPLIER_NAME_MESSAGE,
)
from tests.conftest import CeapSite
from tests.receita import ReceitaHandler, ReceitaSite, archive, csv_line

pytestmark = [pytest.mark.integration, pytest.mark.p0]

SECRET = "test-only-" * 4
KEYS = PersonKeys(SECRET)
PREFIX = "ingestion/company_partners/v1"
Events = list[dict[str, object]]
Job = Callable[..., tuple[int, Events]]

# Suppliers written over three lines of the 2026 fixture: a company, a sole proprietor and a person.
COMPANY, PROPRIETOR, PERSON = "22222222000191", "55555555000100", "00012345600"


def _with_suppliers(csv: bytes) -> bytes:
    lines = csv.splitlines(keepends=True)
    header = lines[0].split(b";")
    name, document = header.index(b'"txtFornecedor"'), header.index(b'"txtCNPJCPF"')
    suppliers = [("Empresa Sintetica LTDA", COMPANY), ("55.555.555 Bia Sintética ME", PROPRIETOR), ("Caio Sá", PERSON)]
    for index, (supplier, number) in enumerate(suppliers, start=1):
        fields = lines[index].split(b";")
        fields[name], fields[document] = f'"{supplier}"'.encode(), f'"{number}"'.encode()
        lines[index] = b";".join(fields)
    return b"".join(lines)


@pytest.fixture(params=["file", pytest.param("s3", marks=pytest.mark.s3)])
def storage(request: pytest.FixtureRequest) -> Storage:
    if request.param == "s3":
        request.getfixturevalue("s3_storage_uri")
        return storage_from_uri(os.environ["RAPADURA_STORAGE_URI"], request.getfixturevalue("s3_client"))
    return storage_from_uri(os.environ["RAPADURA_STORAGE_URI"])


@pytest.fixture
def receita(monkeypatch: pytest.MonkeyPatch) -> Iterator[ReceitaSite]:
    files = {name: archive(csv_line("11111111", name="PESSOA FORA")) for name in FILE_NAMES}
    files["Socios3.zip"] = archive(
        csv_line("11111111", name="PESSOA FORA") + csv_line("22222222", name="JOSÉ SINTÉTICO", digits="123456")
    )
    site = ReceitaSite({"2026-11": {}, "2026-12": files})
    handler = type("Handler", (ReceitaHandler,), {"site": site})
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        monkeypatch.setenv("RAPADURA_RECEITA_BASE_URL", f"http://127.0.0.1:{server.server_address[1]}")
        monkeypatch.setenv("RAPADURA_PERSON_KEY_SECRET", SECRET)
        yield site
        server.shutdown()
        thread.join()


@pytest.fixture
def job(
    storage: Storage, fixed_clock: Callable[[], datetime], capsys: pytest.CaptureFixture[str], receita: ReceitaSite
) -> Job:
    def run(*args: str, suffix: str = "aaaa") -> tuple[int, Events]:
        capsys.readouterr()
        code = main(args or ("partners",), clock=fixed_clock, hex_source=lambda _size: suffix, storage=storage)
        return code, [json.loads(line) for line in capsys.readouterr().out.splitlines()]

    return run


@pytest.fixture
def collected(ceap_site: CeapSite, ceap_server: str, job: Job) -> CeapSite:
    """The CEAP package the partners job starts from."""
    ceap_site.publish(2026, _with_suppliers(ceap_site.read(2026)))
    assert job("ceap")[0] == 0
    return ceap_site


def _rows(storage: Storage, message: str) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = (
        read_latest(storage, "ingestion", "company_partners").read_table(message).to_pylist()
    )
    return rows


def test_the_people_behind_the_suppliers_become_a_package(
    collected: CeapSite, storage: Storage, job: Job, receita: ReceitaSite
) -> None:
    code, events = job()
    assert code == 0, events
    package = read_latest(storage, "ingestion", "company_partners", required_messages=MESSAGES)
    for message in MESSAGES:
        assert package.read_table(message).schema.equals(arrow_schema(message))
    assert [entry["dataset"] for entry in package.manifest["inputs"]] == ["collections_ceap"]  # type: ignore[attr-defined]

    (partner,) = _rows(storage, PARTNER_MESSAGE)
    assert partner["company_root"] == "22222222"
    assert partner["person_key"] == KEYS.person_key("JOSE SINTETICO", "123456")
    assert "123456" not in str(partner)
    assert (partner["source_file"], partner["source_line"]) == ("Socios3.zip", 2)

    by_name = {row["name_key"]: row for row in _rows(storage, SUPPLIER_NAME_MESSAGE)}
    assert by_name[KEYS.name_key("BIA SINTETICA")]["person_key"] is None
    assert by_name[KEYS.name_key("CAIO SA")]["person_key"] == KEYS.person_key("CAIO SA", "123456")
    assert KEYS.name_key("EMPRESA SINTETICA LTDA") not in by_name
    ceap = read_latest(storage, "ingestion", "collections_ceap").read_table("rapadura.collections_ceap.v1.Expense")
    names = dict(zip(ceap.column("record_key").to_pylist(), ceap.column("supplier_name").to_pylist(), strict=True))
    assert names[by_name[KEYS.name_key("CAIO SA")]["expense_record_key"]] == "Caio Sá"

    sources = _rows(storage, SOURCE_FILE_MESSAGE)
    assert [row["file_name"] for row in sources] == list(FILE_NAMES)
    data = receita.months["2026-12"]["Socios3.zip"]
    assert sources[3] == {
        "month": "2026-12",
        "file_name": "Socios3.zip",
        "source_url": f"{os.environ['RAPADURA_RECEITA_BASE_URL']}/2026-12/Socios3.zip",
        "etag": receita.etag(data),
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "row_count": 2,
        "kept_row_count": 1,
        "fetched_at": "2026-12-18T03:00:00Z",
        "key_id": KEYS.key_id,
        "suppliers_digest": sources[0]["suppliers_digest"],
    }


def test_names_stay_in_their_column_and_documents_reach_nothing(
    collected: CeapSite, storage: Storage, job: Job
) -> None:
    code, events = job()
    assert code == 0
    package = read_latest(storage, "ingestion", "company_partners")
    tables = {message: _rows(storage, message) for message in MESSAGES}
    names = [row.pop("partner_name") for row in tables[PARTNER_MESSAGE]]
    assert [normalize_name(str(name)) for name in names] == ["JOSE SINTETICO"]
    stored = json.dumps([tables, package.manifest, events]).upper()
    for private in ("SINT", "CAIO", "PESSOA", "REPRESENTANTE", "123456", "***", SECRET.upper()):
        assert private not in stored
    assert not [key for key in storage.list("rapadura-raw") if "ceap" not in key]


def test_the_same_files_and_suppliers_write_nothing(
    collected: CeapSite, storage: Storage, job: Job, receita: ReceitaSite
) -> None:
    assert job()[0] == 0
    before = storage.list(PREFIX)
    receita.downloads.clear()
    code, events = job(suffix="bbbb")
    assert code == 0
    assert "nothing_changed" in [event["event"] for event in events]
    assert (storage.list(PREFIX), receita.downloads) == (before, [])


@pytest.mark.parametrize("change", ["file", "supplier", "secret", "month"])
def test_a_changed_input_writes_another_package(
    collected: CeapSite,
    storage: Storage,
    job: Job,
    receita: ReceitaSite,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
) -> None:
    assert job()[0] == 0
    if change == "file":
        receita.months["2026-12"]["Socios0.zip"] = archive(csv_line("22222222", name="ANA SINTETICA"))
    elif change == "supplier":
        collected.publish(2026, collected.read(2026).replace(b"Caio S\xc3\xa1", b"Davi S\xc3\xa1"))
        assert job("ceap", suffix="bbbb")[0] == 0
    elif change == "secret":
        monkeypatch.setenv("RAPADURA_PERSON_KEY_SECRET", SECRET[::-1])
    else:
        receita.months["2027-01"] = receita.months["2026-12"]
    assert job(suffix="cccc")[0] == 0
    assert storage.read(f"{PREFIX}/_LATEST").endswith(b"cccc")


@pytest.mark.parametrize(
    "problem", ["missing", "truncated", "longer", "redirect", "not-a-zip", "two-members", "format"]
)
def test_a_broken_source_keeps_the_last_package(
    collected: CeapSite,
    storage: Storage,
    job: Job,
    receita: ReceitaSite,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    problem: str,
) -> None:
    assert job()[0] == 0
    before = storage.list(PREFIX)
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(work))
    files = receita.months["2026-12"]
    files["Socios0.zip"] = archive(csv_line("22222222", name="ANA SINTETICA"))  # a new version to download
    if problem == "missing":
        del files["Socios9.zip"]
    elif problem == "truncated":
        receita.served["Socios9.zip"] = files["Socios9.zip"][:-1]
    elif problem == "longer":
        receita.served["Socios9.zip"] = files["Socios9.zip"] + b"x"
    elif problem == "redirect":
        receita.redirects["Socios9.zip"] = f"{os.environ['RAPADURA_RECEITA_BASE_URL']}/2026-12/Socios8.zip"
    elif problem == "not-a-zip":
        files["Socios9.zip"] = b"not a zip"
    elif problem == "two-members":
        two = tmp_path / "two.zip"
        with zipfile.ZipFile(two, "w") as bundle:
            bundle.writestr("a", b"a")
            bundle.writestr("b", b"b")
        files["Socios9.zip"] = two.read_bytes()
    else:
        files["Socios9.zip"] = archive(b'"22222222";"2"\r\n')
    code, events = job(suffix="bbbb")
    assert code == 1
    assert events[-1]["event"] in {"download_failed", "schema_mismatch"}
    assert storage.list(PREFIX) == before
    assert list(work.iterdir()) == []


def _save(folder: Path, files: dict[str, bytes]) -> list[str]:
    """What a person leaves after downloading the month with a browser, and the arguments to read it."""
    folder.mkdir(exist_ok=True)
    for name, data in files.items():
        (folder / name).write_bytes(data)
    return ["partners", "--folder", str(folder), "--month", "2026-12"]


def test_files_saved_by_a_person_make_the_same_package_without_a_request(
    collected: CeapSite, storage: Storage, job: Job, receita: ReceitaSite, tmp_path: Path
) -> None:
    files = receita.months["2026-12"]
    args = _save(tmp_path / "saved", files)
    (tmp_path / "saved" / "notes.txt").write_text("not a partner file")
    receita.months.clear()  # any request to the server would now fail
    code, events = job(*args)
    assert code == 0, events
    assert receita.downloads == []

    (partner,) = _rows(storage, PARTNER_MESSAGE)
    assert (partner["source_file"], partner["source_line"]) == ("Socios3.zip", 2)
    sources = _rows(storage, SOURCE_FILE_MESSAGE)
    assert [row["file_name"] for row in sources] == list(FILE_NAMES)
    assert {row["etag"] for row in sources} == {""}
    assert sources[3]["month"] == "2026-12"
    assert sources[3]["source_url"] == f"{os.environ['RAPADURA_RECEITA_BASE_URL']}/2026-12/Socios3.zip"
    assert sources[3]["sha256"] == hashlib.sha256(files["Socios3.zip"]).hexdigest()
    assert sources[3]["size_bytes"] == len(files["Socios3.zip"])
    assert {name: (tmp_path / "saved" / name).read_bytes() for name in files} == files


@pytest.mark.parametrize("first", ["by-hand", "server"])
def test_saved_files_already_in_the_last_package_write_nothing(
    collected: CeapSite, storage: Storage, job: Job, receita: ReceitaSite, tmp_path: Path, first: str
) -> None:
    args = _save(tmp_path / "saved", receita.months["2026-12"])
    assert job(*(args if first == "by-hand" else ["partners"]))[0] == 0
    before = storage.list(PREFIX)
    code, events = job(*args, suffix="bbbb")
    assert code == 0
    assert "nothing_changed" in [event["event"] for event in events]
    assert storage.list(PREFIX) == before
    (tmp_path / "saved" / "Socios0.zip").write_bytes(archive(csv_line("22222222", name="ANA SINTETICA")))
    assert job(*args, suffix="cccc")[0] == 0
    assert storage.read(f"{PREFIX}/_LATEST").endswith(b"cccc")


@pytest.mark.parametrize("problem", ["missing", "renamed-copy", "truncated", "older-month", "bad-month", "no-folder"])
def test_a_broken_folder_keeps_the_last_package(
    collected: CeapSite, storage: Storage, job: Job, receita: ReceitaSite, tmp_path: Path, problem: str
) -> None:
    assert job()[0] == 0
    before = storage.list(PREFIX)
    folder = tmp_path / "saved"
    args = _save(folder, receita.months["2026-12"])
    (folder / "Socios0.zip").write_bytes(archive(csv_line("22222222", name="ANA SINTETICA")))
    if problem == "missing":
        (folder / "Socios9.zip").unlink()
    elif problem == "renamed-copy":
        (folder / "Socios9 (1).zip").write_bytes((folder / "Socios9.zip").read_bytes())
    elif problem == "truncated":
        (folder / "Socios9.zip").write_bytes((folder / "Socios9.zip").read_bytes()[:-30])
    elif problem == "older-month":
        args[-1] = "2026-11"
    elif problem == "bad-month":
        args[-1] = "2026-13"
    else:
        args[2] = str(tmp_path / "absent")
    code, events = job(*args, suffix="bbbb")
    schema_problem = problem in {"missing", "renamed-copy", "truncated"}
    assert (code, events[-1]["event"]) == (1, "schema_mismatch" if schema_problem else "run_failed")
    assert storage.list(PREFIX) == before


@pytest.mark.parametrize(
    "args",
    [
        ["partners", "--folder", "."],
        ["partners", "--month", "2026-12"],
        ["ceap", "--folder", ".", "--month", "2026-12"],
    ],
)
def test_folder_and_month_go_together_and_only_with_partners(args: list[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        main(args)
    assert stop.value.code == 2


def test_without_a_ceap_package_the_job_fails(job: Job, receita: ReceitaSite) -> None:
    code, events = job()
    assert (code, events[-1]["event"], receita.downloads) == (1, "run_failed", [])


@pytest.mark.parametrize("secret", [None, "short"])
def test_the_secret_is_required_and_never_logged(
    collected: CeapSite, job: Job, monkeypatch: pytest.MonkeyPatch, secret: str | None
) -> None:
    if secret is None:
        monkeypatch.delenv("RAPADURA_PERSON_KEY_SECRET")
    else:
        monkeypatch.setenv("RAPADURA_PERSON_KEY_SECRET", secret)
    code, events = job()
    assert code == 1
    assert "person_key_secret" in str(events[-1]["error"])
    assert "short" not in str(events[-1]["error"]).replace("too_short", "").replace("too short", "")
