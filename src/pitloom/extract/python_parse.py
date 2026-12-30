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
import re
import warnings
from collections.abc import Callable, Iterable
from contextvars import copy_context
from functools import partial
from pathlib import Path
from typing import Final, TypeVar

from pitloom.core.warning_capture import WARNINGS_LOCK
from pitloom.extract._usage_parse import CHECKS_DEPTH, fits_a_stack, on_stack_for

__all__ = [
    "parse_source",
    "python_limit",
    "with_room_to_parse",
    "with_room_to_parse_files",
]

#: A text of at most this many characters is parsed in place: the deepest that
#: long were parsed within a stack of 512 KiB (Python 3.10, Linux).
_SHORT: Final = 2048
#: A longer word nests no deeper than its first characters: an embedded file
#: in base64 is flat, whatever its size.
_WORD: Final = 8
_LONG_WORDS: Final = re.compile(rf"(\w{{{_WORD}}})\w+", re.ASCII)
_LONG_WORDS_BYTES: Final = re.compile(rb"(\w{%d})\w+" % _WORD)
#: What a coding line, one of the first two, may name; and the codecs that
#: read a word as it is written. UTF-7 makes any text of one.
_LINE_END: Final = re.compile(rb"\r\n?|\n")
_CODING: Final = re.compile(rb"coding[:=]\s*([-\w.]+)")
_PLAIN_CODECS: Final = frozenset(
    (b"utf-8", b"utf8", b"utf_8", b"ascii", b"us-ascii", b"latin-1", b"iso-8859-1")
)

#: How the parser's own text starts for an integer over the digit limit, and
#: for brackets, f-strings and blocks over its fixed depths (Python 3.10 to
#: 3.14).
_DIGITS: Final = "Exceeds the limit ("
_DEPTHS: Final = re.compile(
    r"(?:f-string: )?(?:too many nested |expressions nested too deeply)"
    r"|too many levels of indentation"
)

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


def _keeps_words(source: bytes) -> bool:
    """Whether every codec the first two lines of *source* may name reads a
    word as it is written."""
    named = [
        name.lower()
        for line in _LINE_END.split(source, maxsplit=2)[:2]
        for name in _CODING.findall(line)
    ]
    return _PLAIN_CODECS.issuperset(named)


def _nesting_size(source: str | bytes) -> int:
    """The size of *source* to allow a stack for: of one too large for any
    stack, with each long word cut where it is read as it is written."""
    if CHECKS_DEPTH or fits_a_stack(len(source)):
        return len(source)
    if isinstance(source, bytes):
        if not _keeps_words(source):
            return len(source)
        return len(_LONG_WORDS_BYTES.sub(rb"\1", source))
    return len(_LONG_WORDS.sub(r"\1", source))


def with_room_to_parse_files(call: Callable[[], _T], files: Iterable[Path]) -> _T:
    """:func:`with_room_to_parse` for a *call* that parses each of *files*,
    one by one; one whose size cannot be asked is left to *call*."""
    sizes = [0]
    for path in files:
        try:
            size = path.stat().st_size
            if not CHECKS_DEPTH and not fits_a_stack(size):
                size = _nesting_size(path.read_bytes())
            sizes.append(size)
        except OSError:
            continue
    return with_room_to_parse(call, max(sizes))


def python_limit(exc: BaseException) -> ValueError | None:
    """*exc*, what :func:`parse_source` raised, in Pitloom's words when a
    limit of this Python stopped it, not the text; else ``None``.

    See also: :func:`pitloom.core.json_encoding.parser_limit` (JSON's)."""
    if isinstance(exc, MemoryError):
        return ValueError("too long or nested too deeply for this Python's parser")
    said = str(exc)
    if isinstance(exc, RecursionError) or _DEPTHS.match(said):
        return ValueError("nested too deeply for this Python's parser")
    if said.startswith(_DIGITS):
        return ValueError("an integer of too many digits")
    return None


def parse_source(source: str | bytes, filename: str) -> ast.Module:
    """*source*, the Python text of *filename*, as a module tree
    (:func:`with_room_to_parse`): :func:`ast.parse`, which honours a
    byte-order mark and a coding line in bytes, and raises what it raises.
    What the parser warns of (an invalid escape) is the project's matter and
    is dropped: Python would print it untagged. The filters are process-wide,
    so :data:`~pitloom.core.warning_capture.WARNINGS_LOCK` is held, by this
    thread, which may hold it already."""
    with WARNINGS_LOCK, warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree: ast.Module = with_room_to_parse(
            partial(ast.parse, source, filename), _nesting_size(source)
        )
    return tree
