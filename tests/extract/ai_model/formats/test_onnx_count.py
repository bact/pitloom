# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The count of an ONNX file's messages and strings: equal to what the ``onnx``
package makes of the file, and refused past its bounds.

See also: tests/extract/ai_model/test_onnx_bounds.py (the bounds, as Pitloom
applies them).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from pitloom.extract.ai_model.formats import LimitExceeded, Limits, Malformed
from pitloom.extract.ai_model.formats.onnx_count import (
    MESSAGE_FIELDS,
    OnnxCount,
    count_onnx,
)

_FIXTURES = Path(__file__).parents[3] / "fixtures" / "aimodels"
_MODELS = sorted(_FIXTURES.rglob("*.onnx"))


def _varint(value: int) -> bytes:
    out = b""
    while value > 0x7F:
        out += bytes([value & 0x7F | 0x80])
        value >>= 7
    return out + bytes([value])


def _field(number: int, payload: bytes) -> bytes:
    return _varint(number << 3 | 2) + _varint(len(payload)) + payload


def _count(data: bytes, **limits: int) -> tuple[int, int]:
    return tuple(count_onnx(data, Limits(**limits)))  # type: ignore[return-value]


def _parsed(message: Any) -> OnnxCount:
    """The same count, of a message that the ``onnx`` package parsed."""
    messages, strings = 1, 0
    for field, value in message.ListFields():
        values = [value] if isinstance(value, (str, bytes)) else value
        try:
            held = list(values)
        except TypeError:  # a number, or one message
            held = [values]
        if field.message_type:
            inner = [_parsed(one) for one in held]
            messages += sum(one.messages for one in inner)
            strings += sum(one.strings for one in inner)
        elif field.type in (field.TYPE_STRING, field.TYPE_BYTES):
            strings += len(held)
        elif len(held) > 1 and field.is_packed:
            strings += 1
    return OnnxCount(messages, strings)


def test_the_message_fields_are_those_of_the_onnx_package() -> None:
    """A newer schema holds more: each field of ours must still be there."""
    onnx = pytest.importorskip("onnx")
    found: dict[str, dict[int, str]] = {}
    todo = [onnx.ModelProto.DESCRIPTOR]
    while todo:
        kind = todo.pop()
        name = kind.full_name.removeprefix("onnx.")
        if name not in found:
            held = {f.number: f.message_type for f in kind.fields if f.message_type}
            found[name] = {
                n: one.full_name.removeprefix("onnx.") for n, one in held.items()
            }
            todo += held.values()
    for name, fields in found.items():
        assert fields.items() <= MESSAGE_FIELDS.get(name, {}).items(), name


@pytest.mark.parametrize("path", _MODELS, ids=lambda path: path.name[:40])
def test_a_real_model_counts_as_it_is_parsed(path: Path) -> None:
    onnx = pytest.importorskip("onnx")
    data = path.read_bytes()
    counted = count_onnx(data, Limits())
    assert counted.messages == _parsed(onnx.ModelProto.FromString(data)).messages > 5


def test_every_kind_of_field_counts_as_it_is_parsed() -> None:
    onnx = pytest.importorskip("onnx")
    helper, tensor = onnx.helper, onnx.helper.make_tensor_value_info
    branch = helper.make_graph(
        [helper.make_node("Identity", ["x"], ["y"], name="n")], "b", [], []
    )
    node = helper.make_node(
        "If",
        ["c"],
        ["y"],
        then_branch=branch,
        floats=[0.5] * 2_500,
        ints=[300] * 2_500,
        names=["a", "b"],
    )
    graph = helper.make_graph(
        [node],
        "g",
        [tensor("c", onnx.TensorProto.BOOL, [1, "n"])],
        [],
        [helper.make_tensor("t", onnx.TensorProto.FLOAT, [200], [1.0] * 200)],
    )
    model = helper.make_model(graph, producer_name="p")
    model.metadata_props.add(key="k", value="v" * 300)
    data = model.SerializeToString()
    assert count_onnx(data, Limits()) == _parsed(model)


@pytest.mark.parametrize(
    ("data", "count"),
    [
        (b"", (1, 0)),
        (_field(7, b""), (2, 0)),
        (_field(7, _field(1, b"") * 3), (5, 0)),
        (_field(7, b"") * 2, (3, 0)),
        (_field(2, b"name"), (1, 1)),
        (_field(99, b"not known"), (1, 1)),
        # strings of each length, more than are passed over at once
        (_field(2, b"ab") * 2_500 + _field(7, b""), (2, 2_500)),
        (b"".join(_field(2, b"\n" * (n % 20)) for n in range(2_500)), (1, 2_500)),
        (_field(2, b"") * 5 + _field(7, _field(1, b"") * 1_500), (1_502, 5)),
        (b"\x3b" + _field(2, b"") * 1_500 + b"\x3c", (2, 1_500)),
        (b"\x08\x96\x01" + b"\x09" + b"\x0a" * 8 + b"\x0d" + b"\x0a" * 4, (1, 0)),
        (b"\x08\x01" * 2_500, (1, 0)),
        # the same three kinds under a key of two bytes
        (b"\x80\x02\x01" + b"\x81\x02" + b"x" * 8 + b"\x85\x02" + b"x" * 4, (1, 0)),
        # a key written in more bytes than it needs
        (b"\x88\x80\x00\x01" + b"\x89\x00" + b"\x0a" * 8, (1, 0)),
        (b"\x8d\x00" + b"\x0a" * 4 + b"\xba\x00\x00", (2, 0)),
        ((b"\x08\x01\x0d" + b"\x0a" * 4 + b"\x09" + b"\x0a" * 8) * 1_500, (1, 0)),
        (b"\x88" + b"\x80" * 8 + b"\x00" + b"\x01", (1, 0)),  # ten bytes
        # a group counts itself: what it holds is no message of ours
        (b"\x3b" + _field(7, b"") + b"\x3c" + _field(7, b""), (3, 1)),
        (b"\x3b\x08\x01\x3b\x3c\x3c\x3b\x3c", (4, 0)),
    ],
    ids=[
        "empty",
        "graph",
        "nodes",
        "merged",
        "string",
        "unknown",
        "many-strings",
        "mixed-lengths",
        "few-strings-many-nodes",
        "strings-in-a-group",
        "numbers",
        "many-numbers",
        "long-keys",
        "padded-keys",
        "padded-key-of-a-message",
        "numbers-in-turn",
        "longest-key",
        "group",
        "groups",
    ],
)
def test_what_is_counted(data: bytes, count: tuple[int, int]) -> None:
    assert _count(data) == count


@pytest.mark.parametrize(
    "data",
    [
        b"\x3a",
        b"\x3a\x05\x0a",
        b"\x3a\x80",
        b"\x08",
        b"\x0d\x00",
        b"\x80\x02",
        b"\x85\x02\x00",
        b"\x81\x02\x00",
        b"\x3a\x01\x08\x01",  # a number that runs past its message
        b"\x0e\x00",
        b"\x0f\x00",
        b"\xff" * 11,
        b"\x88" + b"\x80" * 9 + b"\x00" + b"\x01",  # a key of eleven bytes
        b"\x8d" + b"\x80" * 9 + b"\x00" + b"x" * 4,
        b"\x3b",
        b"\x3c",
        b"\x3a\x01\x3b\x3c",
    ],
    ids=lambda data: data.hex(),
)
def test_what_is_not_the_wire_format_is_refused(data: bytes) -> None:
    with pytest.raises(Malformed):
        _count(data)


@pytest.mark.parametrize(
    ("bound", "held", "base"),
    [
        ("max_onnx_messages", _field(1, b""), 2),
        ("max_onnx_strings", _field(2, b"x"), 0),
        ("max_onnx_messages", b"\x3b\x3c", 2),
    ],
    ids=["messages", "strings", "groups"],
)
def test_a_count_over_its_bound_is_refused(bound: str, held: bytes, base: int) -> None:
    most = 10
    _count(_field(7, held * (most - base)), **{bound: most})
    with pytest.raises(LimitExceeded) as caught:
        _count(_field(7, held * (most - base + 1)), **{bound: most})
    assert caught.value.bound == bound


def test_strings_passed_over_at_once_are_held_to_the_bound() -> None:
    data = _field(2, b"") * 1_001  # one, then a thousand that end the file
    assert _count(data, max_onnx_strings=1_001) == (1, 1_001)
    with pytest.raises(LimitExceeded):
        _count(data, max_onnx_strings=1_000)


def test_what_was_counted_before_a_fault_is_refused_first() -> None:
    """A parser makes the objects before it meets the fault."""
    with pytest.raises(LimitExceeded):
        _count(_field(7, _field(1, b"") * 20) + b"\x3c", max_onnx_messages=10)
