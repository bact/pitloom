# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Hand-encoded ML Program parts for the walk's tests: a weight file, a
plain constant of 8 elements, values, attributes and operations, and the
walk's count of a program, or why it has none.

See also: ``test_coreml_program.py`` and ``test_coreml_program_walk.py``
(their users), :mod:`tests.fixtures.coreml_build` (the encoder).
"""

from __future__ import annotations

from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.formats.coreml import MlProgramCount, read_coreml
from tests.fixtures.coreml_build import const, entry, lfield, model, tensor_type, vfield

W = "@model_path/weights/weight.bin"
P = const(tensor_type(4, 2), blob=(W, 128))  # 8 elements
IMM = lfield(2, tensor_type(2)) + lfield(3, lfield(1, b""))
LIST = lfield(2, b"")  # a ValueType.listType, no tensor


def blob(n: int, offset: int, value_type: bytes | None = None) -> bytes:
    """A ``Value`` of *n* elements (or *value_type*) in the weight file at
    *offset*."""
    kind = tensor_type(n) if value_type is None else value_type
    return lfield(2, kind) + lfield(5, lfield(1, W) + vfield(2, offset))


B16, B32 = blob(16, 64), blob(32, 200)


def type_of(op_type: str) -> bytes:
    """An operation's ``type`` field."""
    return lfield(1, op_type)


def attr(name: str | None, value: bytes | None) -> bytes:
    """An operation's ``attributes`` entry."""
    return entry(5, name, value)


def operation(*parts: bytes) -> bytes:
    """A block's ``operations`` entry of *parts*."""
    return lfield(3, b"".join(parts))


def input_value(value: bytes) -> bytes:
    """An operation's input ``x`` bound to *value*."""
    return entry(2, "x", lfield(1, lfield(2, value)))


def count(data: bytes, **limits: int) -> MlProgramCount:
    """The walk's count of the program *data*, under *limits*."""
    found = read_coreml(model(data), Limits(**limits)).ml_program
    assert found is not None
    return found


def outcome(found: MlProgramCount) -> int | str | None:
    """The count of *found*, or why there is none."""
    if found.compressed:
        return "compressed"
    if found.ambiguous:
        return "ambiguous"
    if found.unread is not None:
        return found.unread
    sizes = [shape[0] for shape in found.shapes]
    return None if None in sizes else sum(s for s in sizes if s is not None)
