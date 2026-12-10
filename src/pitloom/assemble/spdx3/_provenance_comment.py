# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The human-readable provenance ``comment`` form: its one writer and its
readers.

A line holds the entries of one form, marked by its prefix:
:data:`PROVENANCE_COMMENT_PREFIX` for today's provenance strings,
:data:`CLAIM_COMMENT_PREFIX` for claim strings
(:class:`pitloom.core.claim.ClaimText`). An element with entries of both
forms has both lines, today's first. After them, each of the element's
source outcomes is a line of its own kind, marked by
:data:`SOURCE_OUTCOME_COMMENT_PREFIX` (``Source outcome/1: Source: ... |
Kind: ... | Outcome: refused | Reason: ...``), in order: no fields line
holds one.

See also: :mod:`pitloom.assemble.spdx3.provenance` (which writes it on an
element and re-exports these names), :mod:`pitloom.core.provenance`
(:func:`~pitloom.core.provenance.escape_provenance_comment_part`).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import NamedTuple

from pitloom.core.claim import (
    Claim,
    ClaimText,
    ParsedClaim,
    SourceOutcome,
    claim_string,
    outcome_string,
    parse_claim_string,
)
from pitloom.core.claim.entry import ClaimEntry, StandInText
from pitloom.core.provenance import escape_provenance_comment_part

#: How a provenance comment line starts (:func:`build_provenance_comment`).
PROVENANCE_COMMENT_PREFIX = "Metadata provenance: "
#: How a provenance comment line of claim strings starts.
CLAIM_COMMENT_PREFIX = "Metadata provenance/2: "
#: How the comment line of one source outcome starts (owner, 2026-12-09).
SOURCE_OUTCOME_COMMENT_PREFIX = "Source outcome/1: "

_ENTRY_SEPARATOR = "; "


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
    """Return the human-readable comment form: a ``"Metadata provenance:
    ..."`` line of the entries of today's form, then a ``"Metadata
    provenance/2: ..."`` line of the claim strings
    (:class:`~pitloom.core.claim.ClaimText`) and the stand-in marks, each
    line only when it has an entry, each part through
    :func:`~pitloom.core.provenance.escape_provenance_comment_part`; then
    one ``"Source outcome/1: ..."`` line per *outcomes*, in order
    (:func:`source_outcome_line`); ``None`` for none of them."""
    old: list[str] = []
    new: list[str] = []
    for field, source in provenance.items():
        if isinstance(source, (ClaimText, StandInText)):
            new += _claim_parts(field, source)
        else:
            old.append(_part(field, source))
    lines = []
    if old:
        lines.append(provenance_comment_line(old))
    if new:
        lines.append(CLAIM_COMMENT_PREFIX + _ENTRY_SEPARATOR.join(new))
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


def provenance_comment_line(parts: Iterable[str]) -> str:
    """One comment line of the ``field: source`` *parts* (already escaped):
    the writer :func:`provenance_comment_parts` reads back."""
    return PROVENANCE_COMMENT_PREFIX + _ENTRY_SEPARATOR.join(parts)


def provenance_comment_parts(line: str) -> list[str] | None:
    """The ``field: source`` parts of one comment *line* written by
    :func:`build_provenance_comment`, or ``None`` for any other line (a
    line of claim strings too: :func:`read_provenance_comment_line`). The
    one reader of that format, as the builder is its one writer."""
    if not line.startswith(PROVENANCE_COMMENT_PREFIX):
        return None
    return line[len(PROVENANCE_COMMENT_PREFIX) :].split(_ENTRY_SEPARATOR)


class ProvenanceCommentLine(NamedTuple):
    """A provenance comment line of either form: its *prefix* (the marker
    of the form) and its ``field: source`` *parts*, as written."""

    prefix: str
    parts: list[str]

    def entry(self, source: str) -> str | ParsedClaim:
        """*source*, the source text of one of :attr:`parts`, read by the
        line's form: a claim string parsed (its comment escapes left as
        written, as for today's form), else the text as it is."""
        if self.prefix == CLAIM_COMMENT_PREFIX:
            return parse_claim_string(source, field="")
        return source

    def with_parts(self, parts: Iterable[str]) -> str:
        """The line of this form with *parts* (already escaped)."""
        return self.prefix + _ENTRY_SEPARATOR.join(parts)


def read_provenance_comment_line(line: str) -> ProvenanceCommentLine | None:
    """*line* as a provenance comment line of either form, picked by its
    prefix; ``None`` for any other line."""
    for prefix in (PROVENANCE_COMMENT_PREFIX, CLAIM_COMMENT_PREFIX):
        if line.startswith(prefix):
            return ProvenanceCommentLine(
                prefix, line[len(prefix) :].split(_ENTRY_SEPARATOR)
            )
    return None
