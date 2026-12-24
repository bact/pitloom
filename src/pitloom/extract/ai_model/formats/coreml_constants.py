# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which constant tensors of an ML Program count as parameters.

- A ``BOOL`` or ``STRING`` tensor never does.
- An integer tensor does not when every use of it is an input that takes a
  setting (:data:`~.coreml_settings.SETTING_INPUTS`): a stride, an axis, a
  shape. One used anywhere else as well, used nowhere, returned by a block
  or given no name of its own is counted: it can be a quantised weight.
- Every other tensor does, a floating-point scalar setting (an epsilon)
  included: nothing in the file tells it from a learned scalar.

A constant is stored in the weight file or in the model file. A weight file
blob is counted once, whichever functions use it. A constant stored in the
model file has no such identity, and each function that uses one weight
holds a copy: of the constants of one type and value, the most that any one
function holds are counted.

Uses are matched by name within one walked block of a function, nested
blocks included. A name comes before its uses, as MIL requires; one name
given to two constants pools their uses, so both are kept unless every use
is a setting.

See also: :mod:`pitloom.extract.ai_model.formats.coreml_program` (the walk).
"""

from __future__ import annotations

import hashlib
from collections import Counter
from typing import TYPE_CHECKING, Final, NamedTuple

from .coreml_settings import SETTING_INPUTS

if TYPE_CHECKING:
    from collections.abc import Iterator

    from .protobuf_wire import Message, WireSource

__all__ = ["Constant", "FunctionConstants", "stored_elements"]

_CHUNK: Final = 1 << 16


class Constant(NamedTuple):
    """A constant tensor.

    Attributes:
        elements: Its element count; ``None`` for no known size.
        value: Its ``Value`` message.
        blob: The ``(fileName, offset)`` it is stored at; ``None`` when it
            is stored in the model file.
    """

    elements: int | None
    value: Message
    blob: tuple[bytes, int] | None


class FunctionConstants:
    """The constants of one walked block of a function: those counted
    whatever their use, and the integer ones, held by name until every use
    has been seen."""

    def __init__(self) -> None:
        self._counted: list[Constant] = []
        self._held: dict[bytes, list[Constant]] = {}
        self._lengths: set[int] = set()
        self._settings: set[bytes] = set()
        self._data: set[bytes] = set()

    def add(self, constant: Constant, name: bytes | None) -> None:
        """Add *constant*, an integer one with its *name* (``None``: no
        integer, or no usable name)."""
        if name is None:
            self._counted.append(constant)
            return
        self._held.setdefault(name, []).append(constant)
        self._lengths.add(len(name))

    def may_hold(self, length: int) -> bool:
        """Whether a name of *length* bytes can be that of a held constant,
        so that no other name needs reading."""
        return length in self._lengths

    def used(self, name: bytes, op_type: bytes = b"", parameter: bytes = b"") -> None:
        """Note a use of *name*: input *parameter* of an operation of
        *op_type*, or, with neither, a use as data."""
        if name not in self._held:
            return
        if parameter in SETTING_INPUTS.get(op_type, ()):
            self._settings.add(name)
        else:
            self._data.add(name)

    def counted(self) -> Iterator[Constant]:
        """The constants that count, every use seen."""
        yield from self._counted
        settings = self._settings - self._data
        for name, constants in self._held.items():
            if name not in settings:
                yield from constants


def _digest(source: WireSource, message: Message) -> bytes:
    """The SHA-256 of the bytes of *message*, read in chunks."""
    digest = hashlib.sha256()
    for start, end in message:
        for pos in range(start, end, _CHUNK):
            digest.update(source.read(pos, min(end, pos + _CHUNK)))
    return digest.digest()


def stored_elements(
    source: WireSource, functions: list[list[Constant]]
) -> list[int | None]:
    """The element counts of the constants each of *functions* stores in the
    model file, of those with one type and value the most in any one
    function. The bytes of a value are read only to compare functions."""
    if len(functions) == 1:
        return [constant.elements for constant in functions[0]]
    most: Counter[tuple[int | None, bytes]] = Counter()
    for constants in functions:
        most |= Counter((c.elements, _digest(source, c.value)) for c in constants)
    return [elements for elements, _digest_of in most.elements()]
