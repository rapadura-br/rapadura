"""The packages the web loader reads, seen by the Python reader and by the contract before E03 S3 (P0-003, AD-36)."""

from __future__ import annotations

from pathlib import Path

import pytest
from google.protobuf import descriptor_pb2

from rapadura_contracts.package import Package, PackageIntegrityError, read_latest
from rapadura_contracts.schema import DESCRIPTOR_SET_ENV, arrow_schema, descriptor_set_path
from rapadura_contracts.storage import FileStorage
from rapadura_testing import sample_publications
from rapadura_testing.sample_publications import CORE_EVIDENCE, CORE_POLITICIAN, INDICIO, POLITICIAN

pytestmark = [pytest.mark.integration, pytest.mark.contract, pytest.mark.p0]


def _read(root: Path) -> Package:
    return read_latest(FileStorage(root), "intelligence", "publication", required_messages=(POLITICIAN, INDICIO))


@pytest.fixture
def samples(sample_packages_dir: Path) -> Path:
    return sample_packages_dir.parent / "publications"


@pytest.fixture
def previous_contract(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The descriptor set as it was before the optional fields."""
    files = descriptor_pb2.FileDescriptorSet.FromString(descriptor_set_path().read_bytes())
    core = {"Politician": CORE_POLITICIAN, "Evidence": CORE_EVIDENCE}
    for file in files.file:
        for message in file.message_type:
            if file.package == "rapadura.publication.v1" and message.name in core:
                kept = [field for field in message.field if field.name in core[message.name]]
                del message.field[:]
                del message.oneof_decl[:]
                message.field.extend(kept)
    path = tmp_path / "previous.binpb"
    path.write_bytes(files.SerializeToString())
    monkeypatch.setenv(DESCRIPTOR_SET_ENV, str(path))


@pytest.mark.parametrize("case", ["first", "second", "empty", "minimal", "later-fields"])
def test_the_current_reader_accepts_older_and_newer_packages(samples: Path, case: str) -> None:
    assert _read(samples / case).run_id


@pytest.mark.parametrize("case", ["schema-missing-column", "schema-wrong-type", "schema-nullable-citation"])
def test_the_current_reader_refuses_other_columns(samples: Path, case: str) -> None:
    with pytest.raises(PackageIntegrityError, match="schema"):
        _read(samples / case)


@pytest.mark.usefixtures("previous_contract")
def test_the_previous_reader_accepts_the_extended_package(samples: Path) -> None:
    assert arrow_schema(POLITICIAN).names == CORE_POLITICIAN
    package = _read(samples / "first")
    assert [row["politician_id"] for row in package.read_table(POLITICIAN).to_pylist()] == [
        "camara:101",
        "camara:102",
        "camara:103",
    ]
    [first, _] = package.read_table(INDICIO).to_pylist()
    assert first["evidence"][0]["record_key"] == f"ceap:{'a' * 64}:1"


def test_samples_regenerate_with_the_same_rows(samples: Path, tmp_path: Path) -> None:
    sample_publications.build(tmp_path)

    assert {path.relative_to(tmp_path) for path in tmp_path.rglob("*")} == {
        path.relative_to(samples) for path in samples.rglob("*")
    }
    for case in ("first", "second", "unsafe", "minimal"):
        for message in (POLITICIAN, INDICIO):
            assert _read(tmp_path / case).read_table(message).equals(_read(samples / case).read_table(message))
