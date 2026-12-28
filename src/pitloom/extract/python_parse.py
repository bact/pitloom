# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Parse a project's own Python (``setup.py``, a Flit module) where a deep
expression would end the process: on Python 3.10, which checks no depth when
it builds the tree, a text that could overflow the stack is parsed on a
thread whose stack fits it (:mod:`pitloom.extract._usage_parse` has the
measures). Any other parse is made as it is, in the caller's thread.

See also: :mod:`pitloom.extract._usage_parse` (the scan of scripts, which
always parses on a thread of its own).
"""

from __future__ import annotations

import ast
from collections.abc import Callable, Iterable
from contextvars import copy_context
from functools import partial
from pathlib import Path
from typing import Final, TypeVar

from pitloom.extract._usage_parse import CHECKS_DEPTH, fits_a_stack, on_stack_for

__all__ = ["parse_source", "with_room_to_parse", "with_room_to_parse_files"]

#: A text of at most this many characters cannot overflow the stack a caller
#: has left: at 128 bytes of stack a character, 256 KiB.
_SHORT: Final = 2048

_T = TypeVar("_T")


def with_room_to_parse(
    call: Callable[[], _T], size: int, *, checks_depth: bool = CHECKS_DEPTH
) -> _T:
    """What *call*, which parses a Python text of *size* bytes or characters,
    returns or raises, made where the parse cannot overflow the stack: in
    this thread on a Python that *checks_depth*, or for a short text.

    Raises:
        MemoryError: The text wants a larger stack than a thread can have.
    """
    if checks_depth or size <= _SHORT:
        return call()
    if not fits_a_stack(size):
        raise MemoryError
    # A thread starts with an empty context: give it the caller's.
    return on_stack_for(partial(copy_context().run, call), size)


def with_room_to_parse_files(call: Callable[[], _T], files: Iterable[Path]) -> _T:
    """:func:`with_room_to_parse` for a *call* that parses each of *files*,
    one by one; one whose size cannot be asked is left to *call*."""
    sizes = [0]
    for path in files:
        try:
            sizes.append(path.stat().st_size)
        except OSError:
            continue
    return with_room_to_parse(call, max(sizes))


def parse_source(source: str | bytes, filename: str) -> ast.Module:
    """*source*, the Python text of *filename*, as a module tree
    (:func:`with_room_to_parse`): :func:`ast.parse`, which honours a
    byte-order mark and a coding line in bytes, and raises what it raises."""
    tree: ast.Module = with_room_to_parse(
        partial(ast.parse, source, filename), len(source)
    )
    return tree
