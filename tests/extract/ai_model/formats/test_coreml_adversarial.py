# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Core ML reader on hostile input: every single-byte truncation, a
seeded byte-flip and splice loop over each fixture, and hand-made files
that lie about their structure (an 11-byte varint, lengths past their
message or the file, nested lengths that lie, groups and undefined wire
types, field number 0, a 1 GB declared string, a flood of fields).

Every outcome is a :class:`CoremlModel` or a :class:`FormatError`, never
another exception; no input makes the reader read more bytes than the file
holds, or do more work than its budget. The proto3 rules (a zero or empty
scalar, a zero-length member, two oneof members, the map rules) are in
``test_coreml.py``, the walk's deep nesting in ``test_coreml_program.py``.

See also: :mod:`pitloom.extract.ai_model.formats.coreml`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import io
import random
import re
import time

import pytest

from pitloom.extract.ai_model.formats import (
    FormatError,
    LimitExceeded,
    Limits,
    Malformed,
    protobuf_wire,
)
from pitloom.extract.ai_model.formats.coreml import CoremlModel, read_coreml
from tests.extract.ai_model.formats.protobuf_builders import (
    COREML_FIXTURES,
    description,
    key,
    lfield,
    metadata,
    model,
    varint,
    vfield,
)

pytestmark = pytest.mark.platform  # reads fixture files

_SMALL = (
    "nn-classifier.mlmodel",
    "glm-classifier.mlmodel",
    "tree-regressor.mlmodel",
    "pipeline-scaler-glm.mlmodel",
)
_PROGRAMS = (
    "silero-vad-ml-program.mlmodel",
    "jina-embeddings-v2-small-en-ml-program.mlmodel",
)
_EDGE = {
    "no-description": bytes.fromhex("0801a23800"),
    "version-0": bytes.fromhex("12120a070a01781a02120052070a01791a021200a23800"),
}
_LIMITS = Limits()
#: Bounds most fixtures exceed somewhere.
_TIGHT = Limits(
    max_coreml_features=1,
    max_coreml_user_defined=1,
    max_coreml_string_bytes=8,
    max_coreml_shape_rank=1,
    max_coreml_operations=5,
    max_coreml_nesting=1,
    max_coreml_work=200,
)

_Outcome = CoremlModel | type[FormatError]


class _Counting(io.BytesIO):
    """Counts every byte read."""

    def __init__(self, data: bytes) -> None:
        super().__init__(data)
        self.total = 0

    def read(self, size: int | None = -1, /) -> bytes:
        data = super().read(size)
        self.total += len(data)
        return data


@pytest.fixture(name="spent")
def _spent(monkeypatch: pytest.MonkeyPatch) -> dict[str, int]:
    """The most work units one read spent (``"most"``), seen by wrapping
    :meth:`~pitloom.extract.ai_model.formats.protobuf_wire.Budget.spend`."""
    seen = {"most": 0}
    original = protobuf_wire.Budget.spend

    def spend(self: protobuf_wire.Budget, units: int = 1) -> None:
        original(self, units)
        seen["most"] = max(seen["most"], self.spent)

    monkeypatch.setattr(protobuf_wire.Budget, "spend", spend)
    return seen


def _outcome(data: bytes, limits: Limits = _LIMITS) -> _Outcome:
    """The model, or the class of the :class:`FormatError` raised; any other
    exception propagates. A file object is read no further than its size."""
    source = _Counting(data)
    try:
        result: _Outcome = read_coreml(source, limits)
    except FormatError as exc:
        result = type(exc)
    assert source.total <= len(data)
    return result


@pytest.fixture(name="fixtures", scope="module")
def _fixtures() -> dict[str, bytes]:
    found = {name: (COREML_FIXTURES / name).read_bytes() for name in _SMALL + _PROGRAMS}
    return found | _EDGE


@pytest.mark.parametrize("name", [*_SMALL, *_EDGE])
def test_every_truncation_of_a_small_file(
    name: str, fixtures: dict[str, bytes]
) -> None:
    data = fixtures[name]
    outcomes = [_outcome(data[:end]) for end in range(len(data))]
    assert Malformed in outcomes  # most cuts land inside a field
    assert isinstance(outcomes[0], CoremlModel)  # an empty file is a message


@pytest.mark.parametrize("name", _PROGRAMS)
def test_truncations_of_an_ml_program(name: str, fixtures: dict[str, bytes]) -> None:
    data = fixtures[name]
    cuts = sorted({*range(0, 600), *range(600, len(data), 211), len(data) - 1})
    outcomes = [_outcome(data[:end]) for end in cuts]
    assert Malformed in outcomes


def _mutated(data: bytes, rng: random.Random) -> bytes:
    out = bytearray(data)
    kind = rng.randrange(4)
    pos = rng.randrange(len(out))
    if kind == 0:  # flip a byte
        out[pos] ^= 1 << rng.randrange(8)
    elif kind == 1:  # a byte at a boundary value
        out[pos] = rng.choice((0x00, 0x01, 0x7F, 0x80, 0xFF))
    elif kind == 2:  # splice a span of the file elsewhere
        span = out[rng.randrange(len(out)) :][: rng.randrange(1, 32)]
        out[pos:pos] = span
    else:  # delete a span
        del out[pos : pos + rng.randrange(1, 16)]
    return bytes(out)


@pytest.mark.parametrize("limits", [_LIMITS, _TIGHT], ids=["default", "tight"])
@pytest.mark.parametrize("name", [*_SMALL, *_PROGRAMS, *_EDGE])
def test_a_seeded_mutation_loop(
    name: str, limits: Limits, fixtures: dict[str, bytes], spent: dict[str, int]
) -> None:
    rng = random.Random(f"coreml:{name}:{limits.max_coreml_work}")
    rounds = 60 if name in _PROGRAMS else 400
    data = fixtures[name]
    seen: set[type[object]] = set()
    for _ in range(rounds):
        outcome = _outcome(_mutated(data, rng), limits)
        seen.add(outcome if isinstance(outcome, type) else CoremlModel)
        assert spent["most"] <= limits.max_coreml_work + 1  # the unit that crossed it
    assert CoremlModel in seen or Malformed in seen


def _type_member(payload: bytes) -> bytes:
    return model(lfield(500, payload))


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"\xff" * 10 + b"\x01", "longer than 10 bytes"),
        (vfield(1, 1)[:1] + b"\xff" * 10 + b"\x01", "longer than 10 bytes"),
        (key(2, 2) + varint(100) + b"short", "past the end of its message"),
        (
            lfield(2, key(1, 2) + varint(50) + b"abc") + lfield(3, b"\x00" * 60),
            "past the end of its message",
        ),
        (
            description(
                lfield(100, lfield(100, lfield(1, b"k") + key(2, 2) + varint(9)))
            ),
            "past the end of its message",
        ),
        (key(2, 2) + varint(1 << 30) + b"x" * 64, "declares 1073741824 bytes"),
        (key(2, 3), "wire type 3"),
        (key(2, 4), "wire type 4"),
        (key(2, 6) + b"\x00", "wire type 6"),
        (key(2, 7) + b"\x00", "wire type 7"),
        (b"\x00\x00", "field number 0"),
        (description(lfield(1, b"\x00")), "field number 0"),
        (_type_member(b"\x0b"), None),  # a group inside an unread member
    ],
    ids=[
        "11-byte-key",
        "11-byte-value",
        "length-past-file",
        "nested-length-past-message",
        "map-value-past-entry",
        "1-gb-string",
        "group-start",
        "group-end",
        "wire-type-6",
        "wire-type-7",
        "field-0",
        "field-0-nested",
        "unread-member",
    ],
)
def test_a_lying_structure_is_malformed(data: bytes, reason: str | None) -> None:
    source = _Counting(data)
    if reason is None:  # a member the reader passes over is never parsed
        assert read_coreml(source, _LIMITS).model_type == "neuralNetwork"
        return
    with pytest.raises(Malformed, match=re.escape(reason)):
        read_coreml(source, _LIMITS)
    assert source.total <= len(data)


def test_a_flood_of_fields_is_stopped_by_the_work_budget() -> None:
    data = vfield(3, 0) * 200_000
    start = time.monotonic()
    with pytest.raises(LimitExceeded) as caught:
        read_coreml(data, Limits(max_coreml_work=10_000))
    assert caught.value.bound == "max_coreml_work"
    assert time.monotonic() - start < 5


def test_a_flood_of_user_defined_entries_is_bounded() -> None:
    entries = lfield(100, lfield(1, b"k") + lfield(2, b"v")) * 10_000
    found = read_coreml(
        model(description(metadata(entries))), Limits(max_coreml_user_defined=4)
    )
    assert found.user_defined == (("k", "v"),)
    assert found.unread == ("max_coreml_user_defined",)


def test_a_packed_shape_of_a_million_dimensions_reads_its_bound_only(
    spent: dict[str, int],
) -> None:
    shape = lfield(1, b"\x01" * 1_000_000)
    data = model(description(lfield(1, lfield(3, lfield(5, shape)))))
    found = read_coreml(data, _LIMITS)
    assert found.inputs[0].shape is None
    assert found.unread == ("max_coreml_shape_rank",)
    assert spent["most"] < 100
