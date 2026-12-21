"""proto -> Arrow bridge (AD-14, AD-29). Message definitions come only from the descriptor set.

The descriptor set is `RAPADURA_DESCRIPTOR_SET` when set, else the nearest `contracts/gen/rapadura.binpb`
above this module (`just contracts::gen` builds it; Docker images and CI build it in a `bufbuild/buf` stage).
Python never uses generated classes.
"""

from __future__ import annotations

import os
from functools import cache
from pathlib import Path

import pyarrow as pa
from google.protobuf import descriptor_pb2, descriptor_pool
from google.protobuf.descriptor import Descriptor

DESCRIPTOR_SET_ENV = "RAPADURA_DESCRIPTOR_SET"

_FDP = descriptor_pb2.FieldDescriptorProto
_SCALARS: dict[int, pa.DataType] = {
    _FDP.TYPE_STRING: pa.utf8(),
    _FDP.TYPE_INT64: pa.int64(),
    _FDP.TYPE_INT32: pa.int32(),
    _FDP.TYPE_BOOL: pa.bool_(),
    _FDP.TYPE_DOUBLE: pa.float64(),
    _FDP.TYPE_ENUM: pa.utf8(),  # holds the value name
}


class UnsupportedProtoTypeError(TypeError):
    """A contract uses a type outside the AD-14 map (Timestamp, Any, map, oneof, or an unmapped scalar)."""


def descriptor_set_path() -> Path:
    """Where the descriptor set is read from."""
    configured = os.environ.get(DESCRIPTOR_SET_ENV)
    if configured:
        return Path(configured)
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "contracts" / "gen" / "rapadura.binpb"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"descriptor set not found: set {DESCRIPTOR_SET_ENV} or run `just contracts::gen` (AD-14)",
    )


@cache
def _load(path: Path) -> tuple[descriptor_pool.DescriptorPool, dict[str, descriptor_pb2.DescriptorProto]]:
    file_set = descriptor_pb2.FileDescriptorSet.FromString(path.read_bytes())
    pool = descriptor_pool.DescriptorPool()
    messages: dict[str, descriptor_pb2.DescriptorProto] = {}

    def collect(prefix: str, message: descriptor_pb2.DescriptorProto) -> None:
        name = f"{prefix}.{message.name}"
        messages[name] = message
        for nested in message.nested_type:
            collect(name, nested)

    for file_proto in file_set.file:
        pool.Add(file_proto)
        for message in file_proto.message_type:
            collect(file_proto.package, message)
    return pool, messages


def load_pool(path: Path | None = None) -> descriptor_pool.DescriptorPool:
    """Descriptor pool built from the descriptor set."""
    return _load((path or descriptor_set_path()).resolve())[0]


def message_descriptor(message_name: str, path: Path | None = None) -> Descriptor:
    """Descriptor of a fully qualified message, e.g. `rapadura.package.v1.Manifest`."""
    return load_pool(path).FindMessageTypeByName(message_name)


def arrow_schema(message_name: str, path: Path | None = None) -> pa.Schema:
    """Arrow schema of a row message, by the fixed AD-14 type map; nullable only for proto3 `optional`."""
    messages = _load((path or descriptor_set_path()).resolve())[1]
    return pa.schema(_fields(message_name, messages, ()))


def _fields(
    message_name: str,
    messages: dict[str, descriptor_pb2.DescriptorProto],
    seen: tuple[str, ...],
) -> list[pa.Field]:
    if message_name not in messages:
        raise KeyError(f"message not in the descriptor set: {message_name}")
    if message_name.startswith("google.protobuf."):
        raise UnsupportedProtoTypeError(f"{message_name} is not allowed in contracts (AD-14)")
    if message_name in seen:
        raise UnsupportedProtoTypeError(f"recursive message {message_name} has no Arrow mapping")
    message = messages[message_name]
    if message.options.map_entry:
        raise UnsupportedProtoTypeError(f"map field {message_name} is not allowed in contracts (AD-14)")
    fields = []
    for field in message.field:
        where = f"{message_name}.{field.name}"
        if field.HasField("oneof_index") and not field.proto3_optional:
            raise UnsupportedProtoTypeError(f"oneof field {where} is not allowed in contracts (AD-14)")
        if field.type == _FDP.TYPE_MESSAGE:
            nested = field.type_name.lstrip(".")
            arrow_type: pa.DataType = pa.struct(_fields(nested, messages, (*seen, message_name)))
        elif field.type in _SCALARS:
            arrow_type = _SCALARS[field.type]
        else:
            raise UnsupportedProtoTypeError(f"{where} has a type outside the AD-14 map")
        if field.label == _FDP.LABEL_REPEATED:
            arrow_type = pa.list_(pa.field("item", arrow_type, nullable=False))
        fields.append(pa.field(field.name, arrow_type, nullable=field.proto3_optional))
    return fields
