"""One I/O seam for package and raw storage on `file://` and `s3://` (AD-15, AD-16, B-2).

Keys are `/`-separated and relative to the storage root given by `RAPADURA_STORAGE_URI`. Only this module
touches the filesystem or S3; everything else in the protocol goes through `Storage`.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Protocol
from urllib.parse import unquote, urlparse

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client


class Storage(Protocol):
    """Byte store addressed by relative keys."""

    def read(self, key: str) -> bytes:
        """Return the bytes at `key`; raise `FileNotFoundError` when absent."""
        ...

    def write(self, key: str, data: bytes) -> None:
        """Write `data` at `key`, replacing any earlier value."""
        ...

    def put_if_absent(self, key: str, data: bytes) -> bool:
        """Create `key` with `data` only when it does not exist. Return False when it already existed (INV-8)."""
        ...

    def exists(self, key: str) -> bool: ...

    def list(self, prefix: str) -> list[str]:
        """Return every key under `prefix`, sorted."""
        ...


def _check_key(key: str) -> str:
    path = PurePosixPath(key)
    if not key or path.is_absolute() or ".." in path.parts or key.endswith("/"):
        raise ValueError(f"invalid storage key: {key!r}")
    return key


class FileStorage:
    """Local directory root (dev and tests)."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, key: str) -> Path:
        return self.root / _check_key(key)

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def _write_temp(self, path: Path, data: bytes) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            # mkstemp creates 0600; packages are read by other services, possibly under another user.
            os.fchmod(handle.fileno(), 0o644)
        return Path(name)

    def write(self, key: str, data: bytes) -> None:
        path = self._path(key)
        os.replace(self._write_temp(path, data), path)

    def put_if_absent(self, key: str, data: bytes) -> bool:
        path = self._path(key)
        temp = self._write_temp(path, data)
        try:
            # A hard link is an atomic create-exclusive: it fails when the target exists, and never leaves a
            # half-written file at the key.
            os.link(temp, path)
        except FileExistsError:
            return False
        finally:
            temp.unlink()
        return True

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def list(self, prefix: str) -> list[str]:
        base = self.root / prefix if prefix else self.root
        if not base.is_dir():
            return []
        keys = (path.relative_to(self.root).as_posix() for path in base.rglob("*") if path.is_file())
        return sorted(key for key in keys if not PurePosixPath(key).name.startswith("."))


class S3Storage:
    """S3-compatible bucket root, with an optional key prefix (prod and the local emulator)."""

    def __init__(self, client: S3Client, bucket: str, prefix: str = "") -> None:
        self.client = client
        self.bucket = bucket
        self.prefix = prefix.strip("/")

    def _key(self, key: str) -> str:
        _check_key(key)
        return f"{self.prefix}/{key}" if self.prefix else key

    def read(self, key: str) -> bytes:
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=self._key(key))
        except self.client.exceptions.NoSuchKey as error:
            raise FileNotFoundError(key) from error
        return response["Body"].read()

    def write(self, key: str, data: bytes) -> None:
        self.client.put_object(Bucket=self.bucket, Key=self._key(key), Body=data)

    def put_if_absent(self, key: str, data: bytes) -> bool:
        from botocore.exceptions import ClientError

        try:
            self.client.put_object(Bucket=self.bucket, Key=self._key(key), Body=data, IfNoneMatch="*")
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") == "PreconditionFailed":
                return False
            raise
        return True

    def exists(self, key: str) -> bool:
        from botocore.exceptions import ClientError

        try:
            self.client.head_object(Bucket=self.bucket, Key=self._key(key))
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise
        return True

    def list(self, prefix: str) -> list[str]:
        full = self._key(prefix) if prefix else self.prefix
        if full:
            full = f"{full.rstrip('/')}/"
        strip = len(f"{self.prefix}/") if self.prefix else 0
        keys: list[str] = []
        paginator = self.client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self.bucket, Prefix=full):
            keys.extend(item["Key"][strip:] for item in page.get("Contents", []))
        return sorted(keys)


def _default_s3_client() -> S3Client:
    """boto3 client configured only from the environment (INV-7): AWS_* keys and AWS_ENDPOINT_URL_S3."""
    import boto3
    from botocore.config import Config

    return boto3.client("s3", config=Config(s3={"addressing_style": "path"}))


def storage_from_uri(uri: str, s3_client: S3Client | None = None) -> Storage:
    """Build the storage for `RAPADURA_STORAGE_URI`: `file://<path>` or `s3://<bucket>[/<prefix>]`."""
    parsed = urlparse(uri)
    if parsed.scheme == "file":
        # `file://./.data` (relative, as in .env.example) parses with netloc ".".
        host = parsed.netloc if parsed.netloc not in ("", "localhost") else ""
        return FileStorage(Path(unquote(host + parsed.path)))
    if parsed.scheme == "s3":
        if not parsed.netloc:
            raise ValueError(f"storage URI without a bucket: {uri!r}")
        return S3Storage(s3_client or _default_s3_client(), parsed.netloc, parsed.path)
    raise ValueError(f"unsupported storage URI scheme: {uri!r}")
