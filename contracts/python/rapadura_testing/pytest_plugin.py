"""Pytest plugin shared by every Rapadura Python service (entry point `pytest11: rapadura`).

Fixtures here answer the test design's testability blockers:

- B-1: `fixed_clock` and `hex_source` are the injectable clock and random-hex source the package protocol
  must accept, so tests can predict `run_id` values (AD-15).
- Architecture improvement 1: `storage_uri` gives every test its own `RAPADURA_STORAGE_URI`, so parallel
  workers never read each other's `_LATEST`. It is autouse: no test can touch the developer's `.data/`.
- B-2: `s3_storage_uri` gives a test its own bucket on the local S3 emulator (infra/compose.test.yaml).
"""

from __future__ import annotations

import hashlib
import os
import random
import time
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from faker import Faker
    from mypy_boto3_s3 import S3Client

FIXED_NOW = datetime(2026, 12, 18, 3, 0, 0, tzinfo=UTC)

MARKERS = {
    "unit": "pure functional core, no I/O",
    "integration": "touches storage, a database or another process",
    "contract": "checks a file against its proto-derived schema (AD-14)",
    "s3": "needs the local S3 emulator (`just services-up`)",
    "p0": "P0 scenario: must pass 100%",
    "p1": "P1 scenario: must pass >=95%",
    "p2": "P2 scenario",
    "p3": "P3 scenario",
}


def pytest_configure(config: pytest.Config) -> None:
    for name, description in MARKERS.items():
        config.addinivalue_line("markers", f"{name}: {description}")


def _seed_for(node_id: str) -> int:
    return int.from_bytes(hashlib.sha256(node_id.encode()).digest()[:8], "big")


@pytest.fixture
def rng(request: pytest.FixtureRequest) -> random.Random:
    """A `random.Random` seeded from the test id: stable across runs, distinct across tests."""
    return random.Random(_seed_for(request.node.nodeid))


@pytest.fixture
def fake(rng: random.Random) -> Faker:
    """pt-BR Faker seeded like `rng`, for names, cities and other non-semantic data."""
    from faker import Faker

    instance = Faker("pt_BR")
    instance.seed_instance(rng.getrandbits(64))
    return instance


@pytest.fixture
def fixed_clock() -> Callable[[], datetime]:
    """Injectable clock frozen at 2026-12-18T03:00:00Z (B-1)."""
    return lambda: FIXED_NOW


@pytest.fixture
def hex_source(rng: random.Random) -> Callable[[int], str]:
    """Injectable random-hex source (B-1): `hex_source(4)` returns 4 deterministic hex characters."""
    return lambda size: "".join(rng.choice("0123456789abcdef") for _ in range(size))


@pytest.fixture(autouse=True)
def storage_uri(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """Per-test `file://` storage root, exported as RAPADURA_STORAGE_URI."""
    root = tmp_path / "storage"
    root.mkdir()
    uri = root.as_uri()
    monkeypatch.setenv("RAPADURA_STORAGE_URI", uri)
    return uri


def _repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "justfile").is_file() and (parent / "contracts").is_dir():
            return parent
    raise RuntimeError("rapadura repository root not found above the contracts package")


@pytest.fixture(scope="session")
def ceap_fixture_dir() -> Path:
    """`fixtures/ceap/`: the only CEAP input PR tests may read (no network, R-021)."""
    return _repo_root() / "fixtures" / "ceap"


@pytest.fixture(scope="session")
def sample_packages_dir() -> Path:
    """`contracts/testdata/packages/`: sample packages shared with the TypeScript library (R-003)."""
    return _repo_root() / "contracts" / "testdata" / "packages"


@pytest.fixture(scope="session")
def s3_client() -> S3Client:
    """boto3 client for the local S3 emulator. Skips locally when not configured; fails in CI."""
    endpoint = os.environ.get("RAPADURA_TEST_S3_ENDPOINT")
    if not endpoint:
        message = "RAPADURA_TEST_S3_ENDPOINT is not set; run `just services-up` and export it (see .env.example)"
        if os.environ.get("CI"):
            pytest.fail(message)
        pytest.skip(message)

    import boto3
    from botocore.config import Config

    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.environ.get("RAPADURA_TEST_S3_ACCESS_KEY", "rapadura-test"),
        aws_secret_access_key=os.environ.get("RAPADURA_TEST_S3_SECRET_KEY", "rapadura-test-only"),
        region_name="us-east-1",
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 2}),
    )
    _wait_until_ready(client, endpoint)
    return client


def _wait_until_ready(client: S3Client, endpoint: str, timeout_s: float = 15.0) -> None:
    """Readiness probe for the emulator container, bounded; not a synchronisation sleep inside a test."""
    deadline = time.monotonic() + timeout_s
    while True:
        try:
            client.list_buckets()
            return
        except Exception as error:
            if time.monotonic() > deadline:
                raise RuntimeError(f"S3 emulator at {endpoint} not ready after {timeout_s}s") from error
            time.sleep(0.25)


@pytest.fixture
def s3_bucket(s3_client: S3Client) -> Iterator[str]:
    """A fresh bucket per test, emptied and removed afterwards."""
    name = f"rapadura-test-{uuid.uuid4().hex[:12]}"
    s3_client.create_bucket(Bucket=name)
    yield name
    listed = s3_client.list_objects_v2(Bucket=name)
    for item in listed.get("Contents", []):
        s3_client.delete_object(Bucket=name, Key=item["Key"])
    s3_client.delete_bucket(Bucket=name)


@pytest.fixture
def s3_storage_uri(s3_bucket: str, monkeypatch: pytest.MonkeyPatch) -> str:
    """Per-test `s3://` storage root on the emulator, exported as RAPADURA_STORAGE_URI."""
    uri = f"s3://{s3_bucket}"
    monkeypatch.setenv("RAPADURA_STORAGE_URI", uri)
    return uri
