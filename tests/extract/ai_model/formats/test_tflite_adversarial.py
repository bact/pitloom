# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The TensorFlow Lite reader on hostile input: every truncation of each
built file, a seeded mutation loop (a fuzz corpus), offsets that lead backwards, to
themselves or past the end, and the aliasing file whose subgraph offsets all
lead to one large subgraph.

Every outcome is a :class:`TfliteModel` or a :class:`FormatError`, never
another exception, and no read looks at more than its budget: each read's
:class:`~pitloom.extract.ai_model.formats.flatbuffers.Budget` is watched.

See also: :mod:`pitloom.extract.ai_model.formats.tflite` and
``test_tflite.py`` (one case per check).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import random
import struct
import time
import tracemalloc

import pytest

from pitloom.extract.ai_model.formats import (
    FormatError,
    LimitExceeded,
    Limits,
    Malformed,
    flatbuffers,
)
from pitloom.extract.ai_model.formats import tflite as tflite_reader
from pitloom.extract.ai_model.formats.tflite import TfliteModel, read_tflite
from tests.fixtures.tflite_build import (
    Signature,
    Table,
    aliased,
    aliased_signatures,
    buffer,
    model,
    offset_buffer,
    rich,
    shared_buffers,
    subgraph,
    tensor,
    tflite,
    with_metadata,
)

_INPUTS = {
    "rich": rich(),
    "shared_buffers": shared_buffers(),
    "offset_buffer": offset_buffer(),
    "with_metadata": with_metadata(),
}
#: A small budget, so a runaway walk ends fast.
_LIMITS = Limits(max_tflite_read_bytes=1 << 20)

_Outcome = TfliteModel | type[FormatError]


# pylint: disable-next=too-few-public-methods
class _Watched(flatbuffers.Budget):
    """A budget that keeps every instance, to check each read's total."""

    made: list[_Watched] = []

    def __init__(self, limit: int, bound: str) -> None:
        super().__init__(limit, bound)
        _Watched.made.append(self)


@pytest.fixture(name="watched")
def _watched(monkeypatch: pytest.MonkeyPatch) -> list[_Watched]:
    _Watched.made = []
    monkeypatch.setattr(tflite_reader, "Budget", _Watched)
    return _Watched.made


def _outcome(
    data: bytes, budgets: list[_Watched], limits: Limits = _LIMITS
) -> _Outcome:
    """The model, or the class of the :class:`FormatError` raised; any other
    exception propagates. The read's budget held, but by the one charge
    that crossed it, which raised."""
    try:
        result: _Outcome = read_tflite(data, limits)
    except LimitExceeded as exc:
        result = type(exc)
        if exc.bound == "max_tflite_read_bytes":
            return result
    except FormatError as exc:
        result = type(exc)
    assert budgets[-1].spent <= limits.max_tflite_read_bytes
    return result


@pytest.mark.parametrize("name", sorted(_INPUTS))
def test_every_truncation_is_refused_or_read(
    name: str, watched: list[_Watched]
) -> None:
    data = _INPUTS[name]
    outcomes = [_outcome(data[:n], watched) for n in range(len(data))]
    assert Malformed in outcomes or any(isinstance(o, type) for o in outcomes)
    assert isinstance(_outcome(data, watched), TfliteModel)


@pytest.mark.parametrize("name", sorted(_INPUTS))
def test_seeded_mutations_are_refused_or_read(
    name: str, watched: list[_Watched]
) -> None:
    data = _INPUTS[name]
    rng = random.Random(f"tflite-{name}")
    read = 0
    for _ in range(400):
        mutated = bytearray(data)
        for _ in range(rng.randint(1, 8)):
            at = rng.randrange(len(mutated))
            mutated[at] = rng.choice((0, 0xFF, 0x7F, 0x80, rng.randrange(256)))
        if rng.random() < 0.3:  # a whole word: a count, an offset
            at = rng.randrange(len(mutated) - 4)
            word = rng.choice(
                (0, 1, 0xFFFF_FFFF, 0x7FFF_FFFF, len(data), -4 & 0xFFFF_FFFF)
            )
            struct.pack_into("<I", mutated, at, word)
        read += isinstance(_outcome(bytes(mutated), watched), TfliteModel)
    assert read  # the loop is not all refusals: it reaches the deep checks


@pytest.mark.parametrize("name", sorted(_INPUTS))
def test_every_byte_flipped_alone_is_refused_or_read(
    name: str, watched: list[_Watched]
) -> None:
    data = _INPUTS[name][:4096]
    tail = _INPUTS[name][4096:]
    for at in range(len(data)):
        mutated = bytearray(data)
        mutated[at] ^= 0xFF
        _outcome(bytes(mutated) + tail, watched)


def _root_field_offset(data: bytes, field: int) -> int:
    """The position of the Model table's slot for *field*."""
    view = flatbuffers.FlatBuffer(data, flatbuffers.Budget(1 << 20, "b"))
    slot = view.root(b"TFL3").slot(field)
    assert slot is not None
    return slot


@pytest.mark.parametrize(
    "target",
    ["itself", "backwards", "past-the-end", "last-byte"],
)
def test_a_root_field_offset_that_leads_nowhere_is_malformed(
    target: str, watched: list[_Watched]
) -> None:
    data = bytearray(_INPUTS["rich"])
    at = _root_field_offset(bytes(data), 2)  # subgraphs
    value = {
        "itself": 0,
        "backwards": -8 & 0xFFFF_FFFF,
        "past-the-end": len(data) - at,
        "last-byte": len(data) - at - 1,
    }[target]
    struct.pack_into("<I", data, at, value)
    outcome = _outcome(bytes(data), watched)
    assert isinstance(outcome, type) and issubclass(outcome, Malformed)


@pytest.mark.parametrize(
    "soffset", [0, 1 << 30, -(1 << 30)], ids=["self", "up", "down"]
)
def test_a_table_whose_vtable_lies_nowhere_is_malformed(
    soffset: int, watched: list[_Watched]
) -> None:
    data = bytearray(_INPUTS["rich"])
    (root,) = struct.unpack_from("<I", data, 0)
    struct.pack_into("<i", data, root, soffset)
    assert _outcome(bytes(data), watched) is Malformed


def test_a_string_without_its_nul_is_malformed(watched: list[_Watched]) -> None:
    data = bytearray(_INPUTS["rich"])
    at = data.index(b"MLIR Converted.\0")
    data[at + 15] = ord("!")
    assert _outcome(bytes(data), watched) is Malformed


def test_a_string_of_invalid_utf8_is_malformed(watched: list[_Watched]) -> None:
    data = bytearray(_INPUTS["rich"])
    at = data.index(b"MLIR Converted.")
    data[at] = 0xFF
    assert _outcome(bytes(data), watched) is Malformed


@pytest.mark.parametrize("field", [1, 2, 4, 6, 7], ids=str)
def test_a_root_vector_count_of_u32_max_is_refused(
    field: int, watched: list[_Watched]
) -> None:
    data = bytearray(_INPUTS["rich"])
    at = _root_field_offset(bytes(data), field)
    (offset,) = struct.unpack_from("<I", data, at)
    struct.pack_into("<I", data, at + offset, 2**32 - 1)
    assert _outcome(bytes(data), watched) is flatbuffers.DeclaredBeyondFile


@pytest.mark.parametrize(
    ("offset", "size"),
    [(2**64 - 1, 1), (1 << 40, 8), (64, 2**64 - 1), (2, 1 << 33)],
    ids=["offset-max", "offset-far", "size-max", "size-far"],
)
def test_a_64_bit_buffer_place_past_the_end_is_refused(
    offset: int, size: int, watched: list[_Watched]
) -> None:
    data = tflite(
        model([subgraph([tensor([1], 1)])], [buffer(offset=offset, size=size)])
    )
    assert _outcome(data, watched) is tflite_reader.BufferBeyondFile


def test_the_aliasing_file_stops_within_its_budget(watched: list[_Watched]) -> None:
    """Many subgraph offsets to one subgraph of many tensors: a few bytes
    of file, a quadratic walk; the budget ends it, early."""
    data = aliased(1024, 1024)
    assert len(data) < 64 * 1024
    started = time.monotonic()
    with pytest.raises(LimitExceeded) as raised:
        read_tflite(data, _LIMITS)
    assert time.monotonic() - started < 10  # generous: 1 MiB of work
    assert raised.value.bound == "max_tflite_read_bytes"
    assert watched[-1].spent <= _LIMITS.max_tflite_read_bytes + 64


def test_an_aliased_table_is_charged_at_each_visit(watched: list[_Watched]) -> None:
    once = read_tflite(aliased(1, 64), _LIMITS)
    many = read_tflite(aliased(32, 64), _LIMITS)
    assert len(many.subgraphs) == 32
    assert many.weights == once.weights  # still one buffer, counted once
    assert many.read_bytes > 30 * (once.read_bytes - 100)
    assert watched[-1].spent == many.read_bytes


def test_empty_tables_are_charged_by_their_number(watched: list[_Watched]) -> None:
    """A tensor table with no field reads only its vtable: the table cost
    bounds such a walk by the tables' number."""
    data = tflite(model([subgraph([Table({}) for _ in range(256)])] * 256))
    with pytest.raises(LimitExceeded):
        read_tflite(data, _LIMITS)
    assert watched[-1].spent > _LIMITS.max_tflite_read_bytes


def _many_weights(count: int, rank: int) -> bytes:
    """*count* tensors, each with a buffer of its own that holds data, each
    of a shape of *rank* distinct large dimensions."""
    tensors = [
        tensor([2**31 - 1 - (i * rank + j) for j in range(rank)], i + 1)
        for i in range(count)
    ]
    return tflite(model([subgraph(tensors)], [buffer(b"w")] * count))


def test_a_weight_keeps_its_count_not_its_shape() -> None:
    """Rank-64 shapes of distinct dimensions (the reviewer's 270 MB case,
    smaller): the read keeps about one number per weight buffer, a few
    hundred bytes, never the shape's 64 numbers (some 2.6 KB). Measured as
    the bytes the result holds, not as time."""
    count = 2000
    data = _many_weights(count, 64)
    tracemalloc.start()
    try:
        before = tracemalloc.get_traced_memory()[0]
        found = read_tflite(data, Limits())
        kept = tracemalloc.get_traced_memory()[0] - before
    finally:
        tracemalloc.stop()
    assert found.weights is not None
    assert len(found.weights) == count
    assert kept < 1024 * count, kept


def _listing(where: str, count: int) -> bytes:
    """A model whose *where* (``inputs``, ``outputs`` or ``signature``)
    names its one tensor *count* times."""
    tensors = [tensor([1], name="x")]
    if where == "signature":
        signatures: list[Signature] = [("s", 0, ["x"] * count, [])]
        return tflite(model([subgraph(tensors)], signatures=signatures))
    listed = [0] * count
    if where == "inputs":
        return tflite(model([subgraph(tensors, inputs=listed)]))
    return tflite(model([subgraph(tensors, outputs=listed)]))


@pytest.mark.parametrize("where", ["inputs", "outputs", "signature"])
def test_a_long_tensor_list_is_read_to_its_listed_entries_only(where: str) -> None:
    """A list naming one tensor 2,000 times, 3 listed: 3 built, and the
    read looks at exactly the bytes of the same list of 3 (the walk's work,
    not its time)."""
    long = read_tflite(_listing(where, 2000), Limits(), 3)
    short = read_tflite(_listing(where, 3), Limits(), 3)
    assert long.read_bytes == short.read_bytes
    built = long.signatures[0].inputs if where == "signature" else getattr(long, where)
    assert len(built) == 3


def test_aliased_signatures_build_one_total_of_names() -> None:
    """256 offsets to one signature whose inputs and outputs are 1,001
    offsets to one map (a 5 KB file, 512,512 names if each list were read
    to its own ``listed``): the signatures and their names together are
    read to ``listed`` each, the work about that of one signature."""
    data = aliased_signatures(256, 1001)
    assert len(data) < 8 * 1024
    one = read_tflite(aliased_signatures(1, 1001), Limits())
    found = read_tflite(data, Limits(), 300)
    assert len(found.signatures) == 256
    names = [n for s in found.signatures for n in (*s.inputs, *s.outputs)]
    assert len(names) == 300 and names[-1] == "x"
    assert [len(s.inputs) for s in found.signatures[:2]] == [300, 0]
    assert found.read_bytes < 2 * one.read_bytes
    many = read_tflite(aliased_signatures(4096, 1001), Limits(), 3)
    assert len(many.signatures) == 3


def test_only_the_main_subgraph_s_inputs_and_outputs_are_read() -> None:
    """A second subgraph's inputs and outputs, here naming no tensor, are
    never read: the main model's are the only ones used."""
    tail = subgraph([], inputs=[7], outputs=[7])
    found = read_tflite(tflite(model([subgraph([tensor([1])], [0]), tail])), _LIMITS)
    assert (len(found.inputs), found.outputs) == (1, ())
