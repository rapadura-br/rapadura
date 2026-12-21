"""The storage seam on file:// (AD-15, B-2): atomic writes, create-exclusive put, listing and URI parsing."""

from pathlib import Path

import pytest

from rapadura_contracts.storage import FileStorage, S3Storage, storage_from_uri

pytestmark = pytest.mark.unit


def test_write_replaces_and_read_returns_the_latest_bytes(tmp_path: Path) -> None:
    storage = FileStorage(tmp_path)

    storage.write("a/b/c.txt", b"first")
    storage.write("a/b/c.txt", b"second")

    assert storage.read("a/b/c.txt") == b"second"
    assert storage.exists("a/b/c.txt")
    assert not storage.exists("a/b/missing.txt")


def test_put_if_absent_keeps_the_first_bytes(tmp_path: Path) -> None:
    storage = FileStorage(tmp_path)

    first = storage.put_if_absent("raw/x.csv", b"original")
    second = storage.put_if_absent("raw/x.csv", b"overwrite")

    assert (first, second) == (True, False)
    assert (tmp_path / "raw" / "x.csv").read_bytes() == b"original"
    assert storage.list("raw") == ["raw/x.csv"]


def test_list_returns_sorted_keys_under_a_prefix_and_skips_temp_files(tmp_path: Path) -> None:
    storage = FileStorage(tmp_path)
    for key in ("p/2.txt", "p/1.txt", "p/sub/3.txt", "q/4.txt"):
        storage.write(key, b"x")
    (tmp_path / "p" / ".half.tmp").write_bytes(b"partial")

    assert storage.list("p") == ["p/1.txt", "p/2.txt", "p/sub/3.txt"]
    assert storage.list("missing") == []
    assert len(storage.list("")) == 4


def test_read_of_a_missing_key_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        FileStorage(tmp_path).read("nope")


@pytest.mark.parametrize("key", ["", "/abs", "../escape", "a/../../b", "dir/"])
def test_keys_cannot_escape_the_root(tmp_path: Path, key: str) -> None:
    with pytest.raises(ValueError, match="invalid storage key"):
        FileStorage(tmp_path).write(key, b"x")


def test_file_uri_maps_to_its_directory(tmp_path: Path) -> None:
    storage = storage_from_uri(tmp_path.as_uri())
    assert isinstance(storage, FileStorage)
    assert storage.root == tmp_path


def test_relative_file_uri_from_env_example_is_relative() -> None:
    storage = storage_from_uri("file://./.data")
    assert isinstance(storage, FileStorage)
    assert storage.root == Path("./.data")


def test_s3_uri_maps_bucket_and_prefix() -> None:
    sentinel_client = object()
    storage = storage_from_uri("s3://rapadura/env/prod", s3_client=sentinel_client)  # type: ignore[arg-type]
    assert isinstance(storage, S3Storage)
    assert (storage.bucket, storage.prefix, storage.client) == ("rapadura", "env/prod", sentinel_client)


@pytest.mark.parametrize("uri", ["s3://", "http://example.org/x", "/plain/path"])
def test_unsupported_uris_are_refused(uri: str) -> None:
    with pytest.raises(ValueError, match="storage URI"):
        storage_from_uri(uri)
