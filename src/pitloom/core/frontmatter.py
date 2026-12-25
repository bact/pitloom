# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The YAML frontmatter of a model or dataset card: the one delimiter rule.

A card's frontmatter opens with a ``---`` line at the start of the text (a
byte order mark and blank lines before it are allowed, and the line may be
indented) and closes with the next ``---`` line indented the same. A
delimiter is a whole line (trailing spaces and tabs allowed, ``\\n`` or
``\\r\\n`` ending it, or the end of the text for the closing one):
``my---set``, ``---not`` and a ``-----`` rule are not.

See also: :mod:`pitloom.enrich.readme` and
:mod:`pitloom.extract.remote._card_description`, the two readers.
"""

from __future__ import annotations

import re

import yaml
from yaml.reader import ReaderError

from pitloom.core.json_encoding import parser_limit

__all__ = ["frontmatter_failure", "opens_frontmatter", "split_frontmatter"]

_LEAD = r"\ufeff?(?:[ \t]*\r?\n)*"
_OPEN = re.compile(_LEAD + r"[ \t]*---[ \t]*\r?\n")
_FRONTMATTER = re.compile(
    _LEAD
    + r"(?P<indent>[ \t]*)---[ \t]*\r?\n"
    + r"(?P<block>.*?)^(?P=indent)---[ \t]*(?:\r?\n|\Z)(?P<rest>.*)",
    re.DOTALL | re.MULTILINE,
)


#: Why a value that parses is not made: PyYAML's own text for it is Python's
#: (``invalid literal for int() with base 10``), and gives no place.
_NOT_MADE = (
    "a value does not fit its YAML type (a date that does not exist, for example)"
)


def _at(mark: yaml.Mark, start: int, text: str) -> str:
    """Where *mark*, a place in the block at *start* of *text*, is in *text*:
    its line and column, from 1."""
    line = text.count("\n", 0, start + mark.index) + 1
    return f" at line {line}, column {mark.column + 1}"


def frontmatter_failure(text: str, exc: Exception) -> Exception:
    """*exc*, what the YAML parser raised for the frontmatter of *text*, with
    each place as a line and column of *text*, not of the block, without the
    line itself (it is one line of a message); a limit of the interpreter in
    Pitloom's words (:func:`~pitloom.core.json_encoding.parser_limit`), as is
    any other failure, whose text is Python's (:data:`_NOT_MADE`)."""
    if (limit := parser_limit(exc)) is not None:
        return limit
    match = _FRONTMATTER.match(text)
    start = 0 if match is None else match.start("block")
    if isinstance(exc, ReaderError):
        line = text.count("\n", 0, start + exc.position) + 1
        character = f"character U+{exc.character:04X}"
        return ValueError(f"{character} at line {line}: {exc.reason}")
    if not isinstance(exc, yaml.MarkedYAMLError):
        return ValueError(_NOT_MADE)
    parts = [
        said + ("" if mark is None else _at(mark, start, text))
        for said, mark in (
            (exc.context, exc.context_mark),
            (exc.problem, exc.problem_mark),
        )
        if said
    ]
    return ValueError(": ".join(parts))


def opens_frontmatter(text: str) -> bool:
    """Whether *text* starts with a frontmatter opening line."""
    return _OPEN.match(text) is not None


def split_frontmatter(text: str) -> tuple[str, str] | None:
    """The frontmatter block of *text* (between its delimiter lines, empty
    for an empty frontmatter) and the text after the closing delimiter;
    ``None`` when *text* does not open one or it is not closed."""
    match = _FRONTMATTER.match(text)
    return None if match is None else (match["block"], match["rest"])
