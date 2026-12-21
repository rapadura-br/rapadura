"""P0-004 on S3 (E01-REQ-02/03, B-2): the raw put is conditional (`If-None-Match: *`) and keeps the first bytes."""

import hashlib

import pytest

from rapadura_contracts.package import put_raw_if_absent
from rapadura_contracts.storage import S3Storage, storage_from_uri

pytestmark = [pytest.mark.integration, pytest.mark.s3, pytest.mark.p0]


def test_second_raw_put_on_s3_keeps_the_original_bytes(s3_client, s3_bucket: str) -> None:
    # Given a raw file stored under its content hash
    storage = S3Storage(s3_client, s3_bucket)
    original = b"original"
    sha = hashlib.sha256(original).hexdigest()
    assert put_raw_if_absent(storage, "ceap", sha, "csv", original) is True

    # When different bytes are put under the same key
    again = storage.put_if_absent(f"rapadura-raw/ceap/{sha}.csv", b"overwrite")

    # Then the put reports "already present" and the bucket still has the original bytes
    assert again is False
    stored = s3_client.get_object(Bucket=s3_bucket, Key=f"rapadura-raw/ceap/{sha}.csv")["Body"].read()
    assert stored == original


def test_s3_storage_reads_writes_and_lists_under_a_prefix(s3_client, s3_bucket: str) -> None:
    storage = storage_from_uri(f"s3://{s3_bucket}/root", s3_client=s3_client)

    storage.write("a/1.txt", b"one")
    storage.write("a/1.txt", b"uno")
    storage.write("a/2.txt", b"two")
    storage.write("b/3.txt", b"three")

    assert storage.read("a/1.txt") == b"uno"
    assert storage.list("a") == ["a/1.txt", "a/2.txt"]
    assert storage.list("") == ["a/1.txt", "a/2.txt", "b/3.txt"]
    assert storage.exists("b/3.txt")
    assert not storage.exists("b/missing.txt")
    with pytest.raises(FileNotFoundError):
        storage.read("b/missing.txt")
    keys = [item["Key"] for item in s3_client.list_objects_v2(Bucket=s3_bucket)["Contents"]]
    assert sorted(keys) == ["root/a/1.txt", "root/a/2.txt", "root/b/3.txt"]
