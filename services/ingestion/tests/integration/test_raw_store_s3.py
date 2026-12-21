"""P0-004 (R-007, INV-8): the raw store keeps the original bytes on file:// and on S3."""

import hashlib

import pytest
from rapadura_contracts.package import put_raw_if_absent, raw_key
from rapadura_contracts.storage import S3Storage, Storage, storage_from_uri

pytestmark = [pytest.mark.integration, pytest.mark.p0]


@pytest.fixture(params=["file", pytest.param("s3", marks=pytest.mark.s3)])
def storage(request: pytest.FixtureRequest, storage_uri: str) -> Storage:
    if request.param == "s3":
        return S3Storage(request.getfixturevalue("s3_client"), request.getfixturevalue("s3_bucket"))
    return storage_from_uri(storage_uri)


def test_second_write_of_the_same_raw_key_keeps_the_original_bytes(storage: Storage) -> None:
    # Given a CEAP file stored under its content hash
    original = b"original"
    sha256 = hashlib.sha256(original).hexdigest()
    key = raw_key("ceap", sha256, "csv")
    assert put_raw_if_absent(storage, "ceap", sha256, "csv", original) is True

    # When the same key is written again, with the same bytes and with different ones
    same = put_raw_if_absent(storage, "ceap", sha256, "csv", original)
    different = storage.put_if_absent(key, b"overwrite")

    # Then both report "already present" and the original bytes survive
    assert (same, different) == (False, False)
    assert storage.read(key) == original
