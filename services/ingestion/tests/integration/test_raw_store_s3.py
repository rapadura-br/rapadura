"""P0-004 (R-007) lands here in E01: the raw store keeps the original bytes on file:// and on S3."""

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.p0]


@pytest.mark.skip(reason="E01: raw_store does not exist yet; ATDD (AT) turns this into a failing test first")
@pytest.mark.parametrize("backend", ["file", "s3"])
def test_second_write_of_the_same_raw_key_keeps_the_original_bytes(backend: str) -> None:
    raise NotImplementedError
