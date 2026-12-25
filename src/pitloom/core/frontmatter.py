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


def _at(mark: yaml.Mark, start: int, text: str) -> str:
    """Where *mark*, a place in the block at *start* of *text*, is in *text*:
    its line and column, from 1, then the line itself as the parser cuts it."""
    line = text.count("\n", 0, start + mark.index) + 1
    shown = f"at line {line}, column {mark.column + 1}"
    snippet = mark.get_snippet()
    return shown if snippet is None else f"{shown}: {snippet}"


def frontmatter_failure(text: str, exc: Exception) -> Exception:
    """*exc*, what the YAML parser raised for the frontmatter of *text*, with
    each place as a line of *text*, not of the block, and no mention of the
    string the parser was given; a limit of the interpreter in Pitloom's words
    (:func:`~pitloom.core.json_encoding.parser_limit`); *exc* itself when it
    is neither."""
    if (limit := parser_limit(exc)) is not None:
        return limit
    match = _FRONTMATTER.match(text)
    start = 0 if match is None else match.start("block")
    if isinstance(exc, ReaderError):
        line = text.count("\n", 0, start + exc.position) + 1
        character = f"character U+{exc.character:04X}"
        return ValueError(f"{character} at line {line}: {exc.reason}")
    if not isinstance(exc, yaml.MarkedYAMLError):
        return exc
    parts: list[str] = []
    for said, mark in (
        (exc.context, exc.context_mark),
        (exc.problem, exc.problem_mark),
    ):
        parts.extend([said] if said else [])
        parts.extend([_at(mark, start, text)] if mark is not None else [])
    return ValueError(" ".join(parts))


def opens_frontmatter(text: str) -> bool:
    """Whether *text* starts with a frontmatter opening line."""
    return _OPEN.match(text) is not None


def split_frontmatter(text: str) -> tuple[str, str] | None:
    """The frontmatter block of *text* (between its delimiter lines, empty
    for an empty frontmatter) and the text after the closing delimiter;
    ``None`` when *text* does not open one or it is not closed."""
    match = _FRONTMATTER.match(text)
    return None if match is None else (match["block"], match["rest"])
