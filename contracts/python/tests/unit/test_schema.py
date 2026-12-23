"""P0-003 / E01-REQ-10: the AD-14 type map, nullable only for proto3 `optional` (AD-29), forbidden types rejected."""

from pathlib import Path

import pyarrow as pa
import pytest
from google.protobuf import descriptor_pb2

from rapadura_contracts.package import file_name_for
from rapadura_contracts.schema import (
    DESCRIPTOR_SET_ENV,
    UnsupportedProtoTypeError,
    arrow_schema,
    descriptor_set_path,
    message_descriptor,
)

pytestmark = [pytest.mark.unit, pytest.mark.p0]

F = descriptor_pb2.FieldDescriptorProto


def _field(name: str, number: int, kind: int, **extra: object) -> F:
    return F(name=name, number=number, type=kind, label=extra.pop("label", F.LABEL_OPTIONAL), **extra)


def _write_set(tmp_path: Path, *files: descriptor_pb2.FileDescriptorProto) -> Path:
    path = tmp_path / "test.binpb"
    path.write_bytes(descriptor_pb2.FileDescriptorSet(file=list(files)).SerializeToString())
    return path


def _type_map_file() -> descriptor_pb2.FileDescriptorProto:
    item = descriptor_pb2.DescriptorProto(
        name="Item",
        field=[_field("code", 1, F.TYPE_STRING)],
    )
    row = descriptor_pb2.DescriptorProto(
        name="Row",
        field=[
            _field("text", 1, F.TYPE_STRING),
            _field("big", 2, F.TYPE_INT64),
            _field("small", 3, F.TYPE_INT32),
            _field("flag", 4, F.TYPE_BOOL),
            _field("ratio", 5, F.TYPE_DOUBLE),
            _field("color", 6, F.TYPE_ENUM, type_name=".t.v1.Color"),
            _field("tags", 7, F.TYPE_STRING, label=F.LABEL_REPEATED),
            _field("item", 8, F.TYPE_MESSAGE, type_name=".t.v1.Item"),
            _field("items", 9, F.TYPE_MESSAGE, type_name=".t.v1.Item", label=F.LABEL_REPEATED),
            _field("maybe", 10, F.TYPE_INT64, oneof_index=0, proto3_optional=True),
        ],
        oneof_decl=[descriptor_pb2.OneofDescriptorProto(name="_maybe")],
    )
    color = descriptor_pb2.EnumDescriptorProto(
        name="Color",
        value=[descriptor_pb2.EnumValueDescriptorProto(name="COLOR_UNSPECIFIED", number=0)],
    )
    return descriptor_pb2.FileDescriptorProto(
        name="t/v1/row.proto", package="t.v1", syntax="proto3", message_type=[item, row], enum_type=[color]
    )


def test_type_map_covers_every_allowed_kind(tmp_path: Path) -> None:
    # Given a descriptor set with every kind AD-14 allows
    path = _write_set(tmp_path, _type_map_file())

    # When the row message is mapped to Arrow
    schema = arrow_schema("t.v1.Row", path)

    # Then each field follows the fixed map, and only the proto3 optional is nullable
    item = pa.struct([pa.field("code", pa.utf8(), nullable=False)])
    expected = pa.schema(
        [
            pa.field("text", pa.utf8(), nullable=False),
            pa.field("big", pa.int64(), nullable=False),
            pa.field("small", pa.int32(), nullable=False),
            pa.field("flag", pa.bool_(), nullable=False),
            pa.field("ratio", pa.float64(), nullable=False),
            pa.field("color", pa.utf8(), nullable=False),
            pa.field("tags", pa.list_(pa.field("item", pa.utf8(), nullable=False)), nullable=False),
            pa.field("item", item, nullable=False),
            pa.field("items", pa.list_(pa.field("item", item, nullable=False)), nullable=False),
            pa.field("maybe", pa.int64(), nullable=True),
        ]
    )
    assert schema.equals(expected)


def _single_message_file(
    *fields: F, nested: list[descriptor_pb2.DescriptorProto] | None = None, oneofs: int = 0
) -> descriptor_pb2.FileDescriptorProto:
    row = descriptor_pb2.DescriptorProto(
        name="Bad",
        field=list(fields),
        nested_type=nested or [],
        oneof_decl=[descriptor_pb2.OneofDescriptorProto(name=f"choice{i}") for i in range(oneofs)],
    )
    return descriptor_pb2.FileDescriptorProto(
        name="t/v1/bad.proto", package="t.v1", syntax="proto3", message_type=[row], dependency=[]
    )


def test_timestamp_is_rejected(tmp_path: Path) -> None:
    timestamp = descriptor_pb2.FileDescriptorProto(
        name="google/protobuf/timestamp.proto",
        package="google.protobuf",
        syntax="proto3",
        message_type=[
            descriptor_pb2.DescriptorProto(
                name="Timestamp",
                field=[_field("seconds", 1, F.TYPE_INT64), _field("nanos", 2, F.TYPE_INT32)],
            )
        ],
    )
    bad = _single_message_file(_field("at", 1, F.TYPE_MESSAGE, type_name=".google.protobuf.Timestamp"))
    bad.dependency.append("google/protobuf/timestamp.proto")
    path = _write_set(tmp_path, timestamp, bad)

    with pytest.raises(UnsupportedProtoTypeError, match=r"google\.protobuf\.Timestamp"):
        arrow_schema("t.v1.Bad", path)


def test_map_is_rejected(tmp_path: Path) -> None:
    entry = descriptor_pb2.DescriptorProto(
        name="LabelsEntry",
        field=[_field("key", 1, F.TYPE_STRING), _field("value", 2, F.TYPE_STRING)],
        options=descriptor_pb2.MessageOptions(map_entry=True),
    )
    bad = _single_message_file(
        _field("labels", 1, F.TYPE_MESSAGE, type_name=".t.v1.Bad.LabelsEntry", label=F.LABEL_REPEATED),
        nested=[entry],
    )
    with pytest.raises(UnsupportedProtoTypeError, match="map field"):
        arrow_schema("t.v1.Bad", _write_set(tmp_path, bad))


def test_oneof_is_rejected(tmp_path: Path) -> None:
    bad = _single_message_file(
        _field("a", 1, F.TYPE_STRING, oneof_index=0), _field("b", 2, F.TYPE_INT64, oneof_index=0), oneofs=1
    )
    with pytest.raises(UnsupportedProtoTypeError, match=r"oneof field t\.v1\.Bad\.a"):
        arrow_schema("t.v1.Bad", _write_set(tmp_path, bad))


@pytest.mark.parametrize("kind", [F.TYPE_FLOAT, F.TYPE_BYTES, F.TYPE_UINT32, F.TYPE_SINT64, F.TYPE_FIXED64])
def test_scalars_outside_the_map_are_rejected(tmp_path: Path, kind: int) -> None:
    bad = _single_message_file(_field("value", 1, kind))
    with pytest.raises(UnsupportedProtoTypeError, match=r"t\.v1\.Bad\.value"):
        arrow_schema("t.v1.Bad", _write_set(tmp_path, bad))


def test_recursive_message_is_rejected(tmp_path: Path) -> None:
    bad = _single_message_file(_field("child", 1, F.TYPE_MESSAGE, type_name=".t.v1.Bad"))
    with pytest.raises(UnsupportedProtoTypeError, match="recursive"):
        arrow_schema("t.v1.Bad", _write_set(tmp_path, bad))


def test_unknown_message_is_a_key_error(tmp_path: Path) -> None:
    with pytest.raises(KeyError, match=r"t\.v1\.Missing"):
        arrow_schema("t.v1.Missing", _write_set(tmp_path, _type_map_file()))


def test_descriptor_set_env_overrides_the_repository_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _write_set(tmp_path, _type_map_file())
    monkeypatch.setenv(DESCRIPTOR_SET_ENV, str(path))

    assert descriptor_set_path() == path
    assert arrow_schema("t.v1.Row").names[:2] == ["text", "big"]


def test_repository_descriptor_set_is_found_without_the_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(DESCRIPTOR_SET_ENV, raising=False)
    path = descriptor_set_path()
    assert path.parts[-3:] == ("contracts", "gen", "rapadura.binpb")


def test_expense_contract_has_the_arch_epic_columns_and_no_personal_data() -> None:
    # E01-REQ-10, E01-REQ-22: 33 columns in contract order; cpf and txtPassageiro never reach the package
    schema = arrow_schema("rapadura.collections_ceap.v1.Expense")

    assert len(schema) == 33
    assert schema.names[:3] == ["record_key", "raw_key", "source_line"]
    assert schema.names[-1] == "document_url"
    assert not {"cpf", "passenger", "txtPassageiro"} & set(schema.names)
    nullable = [field.name for field in schema if field.nullable]
    assert nullable == [
        "legislature_year",
        "legislature_code",
        "issue_date",
        "disallowed_value_cents",
        "refund_payment_date",
        "refund_value_cents",
    ]
    assert schema.field("net_value_cents").type == pa.int64()
    assert schema.field("legislature_year").type == pa.int32()


def test_source_file_contract_matches_the_arch_epic() -> None:
    schema = arrow_schema("rapadura.collections_ceap.v1.SourceFile")
    assert schema.names == [
        "year",
        "source_url",
        "raw_key",
        "sha256",
        "size_bytes",
        "row_count",
        "fetched_at",
        "first_seen_run_id",
        "content_sha256",
    ]
    assert not any(field.nullable for field in schema)


def test_review_decision_contract_contains_only_the_current_decision() -> None:
    name = "rapadura.review_decisions.v1.ReviewDecision"
    assert file_name_for(name) == "review_decisions.parquet"
    assert arrow_schema(name) == pa.schema(
        [
            pa.field("indicio_id", pa.utf8(), nullable=False),
            pa.field("rule_version", pa.int32(), nullable=False),
            pa.field("decision", pa.utf8(), nullable=False),
            pa.field("decided_at", pa.utf8(), nullable=False),
        ]
    )
    decision = message_descriptor(name).fields_by_name["decision"]
    assert [value.name for value in decision.enum_type.values] == [
        "REVIEW_DECISION_UNSPECIFIED",
        "REVIEW_DECISION_CONFIRMED",
        "REVIEW_DECISION_DISCARDED",
    ]
