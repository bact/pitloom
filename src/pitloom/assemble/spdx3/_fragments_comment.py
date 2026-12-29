# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Each entry of a merged comment, once.

Two SBOMs that state the same of one element each bring their provenance
lines. Of a merged comment, an entry of a provenance line, a claim string's
line and a source outcome's line given twice is kept once, and one given
with and without the class of its reason is one, kept classed; a provenance
line left empty goes. Two different claims of one field both stay (nothing
is lost), and every other line is text, kept as it is.

See also: :mod:`pitloom.assemble.spdx3._fragments_props` (the caller),
:mod:`pitloom.assemble.spdx3._fragments_classless` (the class of a reason) and
:mod:`pitloom.assemble.spdx3._provenance_comment` (the lines).
"""

from __future__ import annotations

from collections.abc import Iterator

from pitloom.assemble.spdx3._fragments_classless import classless_line
from pitloom.assemble.spdx3._provenance_comment import (
    claim_comment_line,
    claim_comment_parts,
    read_source_outcome_line,
)
from pitloom.core.claim.line import is_claim_line

__all__ = ["said_once"]


def _is_alone(line: str) -> bool:
    """Whether *line* is one statement by itself: a claim string's line or a
    source outcome's."""
    return is_claim_line(line) or read_source_outcome_line(line) is not None


def _key(item: str, *, part: bool) -> str:
    """What tells *item*, a part of a provenance line or a line that stands
    alone, from another: the text less the class of its reason."""
    return f"{'part' if part else 'line'} {classless_line(item)}"


def _items(lines: list[str]) -> Iterator[tuple[str, str]]:
    """Each statement of *lines*, with its :func:`_key`."""
    for line in lines:
        parts = claim_comment_parts(line)
        if parts is not None:
            yield from ((_key(part, part=True), part) for part in parts)
        elif _is_alone(line):
            yield _key(line, part=False), line


def said_once(comment: str) -> str:
    """*comment* with each statement once (see the module), at the place of
    the first, with the class of its reason when any of them has it."""
    lines = comment.split("\n")
    spelled: dict[str, str] = {}
    for key, item in _items(lines):
        spelled[key] = max(spelled.get(key, ""), item, key=len)
    kept: list[str] = []
    for line in lines:
        parts = claim_comment_parts(line)
        if parts is not None:
            found = [spelled.pop(_key(part, part=True), None) for part in parts]
            if said := [part for part in found if part is not None]:
                kept.append(claim_comment_line(said))
        elif not _is_alone(line):
            kept.append(line)
        elif (one := spelled.pop(_key(line, part=False), None)) is not None:
            kept.append(one)
    return "\n".join(kept)
