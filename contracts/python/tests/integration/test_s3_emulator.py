"""Guards the emulator choice behind B-2: the local S3 must refuse a second conditional put (P0-004 prerequisite)."""

import pytest
from botocore.exceptions import ClientError

pytestmark = [pytest.mark.integration, pytest.mark.s3, pytest.mark.p0]


def test_conditional_put_keeps_the_original_bytes(s3_client, s3_bucket: str) -> None:
    # Given a raw object written with If-None-Match: *
    s3_client.put_object(Bucket=s3_bucket, Key="ceap/abc.csv", Body=b"original", IfNoneMatch="*")

    # When the same key is written again with the same precondition
    with pytest.raises(ClientError) as rejected:
        s3_client.put_object(Bucket=s3_bucket, Key="ceap/abc.csv", Body=b"overwrite", IfNoneMatch="*")

    # Then the emulator refuses it and the original bytes survive
    assert rejected.value.response["Error"]["Code"] == "PreconditionFailed"
    stored = s3_client.get_object(Bucket=s3_bucket, Key="ceap/abc.csv")["Body"].read()
    assert stored == b"original"


def test_s3_storage_uri_points_at_the_test_bucket(s3_storage_uri: str, s3_bucket: str) -> None:
    assert s3_storage_uri == f"s3://{s3_bucket}"
