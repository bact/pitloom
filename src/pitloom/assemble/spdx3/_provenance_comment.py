# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The human-readable provenance ``comment`` form: its one writer and its
readers.

A line of claim strings (:class:`pitloom.core.claim.ClaimText`) starts with
:data:`CLAIM_COMMENT_PREFIX`. After it, each of the element's
source outcomes is a line of its own kind, marked by
:data:`SOURCE_OUTCOME_COMMENT_PREFIX` (``Source outcome/1: Source: ... |
Kind: ... | Outcome: refused | Reason: ...``), in order: no fields line
holds one.

See also: :mod:`pitloom.assemble.spdx3.provenance` (which writes it on an
element and re-exports these names), :mod:`pitloom.core.provenance`
(:func:`~pitloom.core.provenance.escape_provenance_comment_part`).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import Final

from pitloom.core.claim import (
    Claim,
    SourceOutcome,
    claim_string,
    outcome_string,
)
from pitloom.core.claim.entry import ClaimEntry, StandInText
from pitloom.core.invalid_claim import is_no_entry, refuse_text
from pitloom.core.provenance import escape_provenance_comment_part

#: How a provenance comment line of claim strings starts.
CLAIM_COMMENT_PREFIX = "Metadata provenance/2: "
#: How the comment line of one source outcome starts (owner, 2026-12-09).
SOURCE_OUTCOME_COMMENT_PREFIX = "Source outcome/1: "

_ENTRY_SEPARATOR = "; "
#: How a provenance comment line of any version starts; that of
#: 0.25.2 states none.
_ANY_VERSION: Final = re.compile(r"Metadata provenance(?:/[0-9]+)?: ")


def _part(field: str, source: str) -> str:
    return (
        f"{escape_provenance_comment_part(field, field=True)}: "
        f"{escape_provenance_comment_part(source)}"
    )


def _claim_parts(field: str, source: str) -> list[str]:
    """The parts of a ``Metadata provenance/2:`` line for *source*, the
    entry of *field*: one per claim a
    :class:`~pitloom.core.claim.ClaimEntry` keeps, the claim string as it
    is for any other; a stand-in mark as ``Technique: <its technique>``."""
    if isinstance(source, ClaimEntry):
        return [_part(field, claim_string(claim)) for claim in source.claims]
    if isinstance(source, StandInText):
        mark = Claim(field=field, technique=source.technique)
        return [_part(field, claim_string(mark))]
    return [_part(field, source)]


def build_provenance_comment(
    provenance: dict[str, str], outcomes: Sequence[SourceOutcome] = ()
) -> str | None:
    """Return the human-readable comment form: a ``"Metadata provenance/2:
    ..."`` line of the claim strings
    (:class:`~pitloom.core.claim.ClaimText`) and the stand-in marks, only
    when there is an entry (a blank one is none), each part through
    :func:`~pitloom.core.provenance.escape_provenance_comment_part`; then
    one ``"Source outcome/1: ..."`` line per *outcomes*, in order
    (:func:`source_outcome_line`); ``None`` for none of them.

    Raises:
        pitloom.messages.CodedValueError: An entry, a library caller's, is
            text (``claim-invalid/entry``).
    """
    refuse_text(provenance)
    parts: list[str] = []
    for field, source in provenance.items():
        if not is_no_entry(source):
            parts += _claim_parts(field, source)
    lines = []
    if parts:
        lines.append(claim_comment_line(parts))
    lines += [source_outcome_line(outcome) for outcome in outcomes]
    return "\n".join(lines) or None


def source_outcome_line(outcome: SourceOutcome) -> str:
    """The comment line of *outcome*: :data:`SOURCE_OUTCOME_COMMENT_PREFIX`
    and its string (:func:`~pitloom.core.claim.outcome_string`, one line:
    a line break in a value is written as its escape, a ``|`` as
    ``\\u007c``)."""
    return SOURCE_OUTCOME_COMMENT_PREFIX + outcome_string(outcome)


def read_source_outcome_line(line: str) -> str | None:
    """The outcome string of *line*, a source outcome's comment line
    (:func:`source_outcome_line`), as written; ``None`` for any other
    line."""
    if not line.startswith(SOURCE_OUTCOME_COMMENT_PREFIX):
        return None
    return line[len(SOURCE_OUTCOME_COMMENT_PREFIX) :]


def claim_comment_line(parts: Iterable[str]) -> str:
    """One comment line of the ``field: claim string`` *parts* (already
    escaped), which :func:`claim_comment_parts` reads back."""
    return CLAIM_COMMENT_PREFIX + _ENTRY_SEPARATOR.join(parts)


def claim_comment_parts(line: str) -> list[str] | None:
    """The ``field: claim string`` parts of one comment *line*, as written;
    ``None`` for any other line."""
    if not line.startswith(CLAIM_COMMENT_PREFIX):
        return None
    return line[len(CLAIM_COMMENT_PREFIX) :].split(_ENTRY_SEPARATOR)


def provenance_line_parts(line: str) -> tuple[str, list[str]] | None:
    """The start of a provenance comment *line* of any version, and its parts
    as written; ``None`` for any other line. The parts of a version but
    today's are text."""
    start = _ANY_VERSION.match(line)
    if start is None:
        return None
    return start.group(), line[start.end() :].split(_ENTRY_SEPARATOR)
