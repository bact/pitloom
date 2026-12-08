# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The human-readable provenance ``comment`` form: its one writer and its
readers.

A line holds the entries of one form, marked by its prefix:
:data:`PROVENANCE_COMMENT_PREFIX` for today's provenance strings,
:data:`CLAIM_COMMENT_PREFIX` for claim strings
(:class:`pitloom.core.claim.ClaimText`) and, after them, an element's
source outcomes, each an entry named
:data:`~pitloom.core.claim.SOURCE_OUTCOME_KEY`
(``source_outcome: Source: ... | Outcome: refused | Reason: ...``). An
element with entries of both forms has both lines, today's first.

See also: :mod:`pitloom.assemble.spdx3.provenance` (which writes it on an
element and re-exports these names), :mod:`pitloom.core.provenance`
(:func:`~pitloom.core.provenance.escape_provenance_comment_part`).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import NamedTuple

from pitloom.core.claim import (
    SOURCE_OUTCOME_KEY,
    ClaimText,
    ParsedClaim,
    SourceOutcome,
    outcome_string,
    parse_claim_string,
)
from pitloom.core.provenance import escape_provenance_comment_part

#: How a provenance comment line starts (:func:`build_provenance_comment`).
PROVENANCE_COMMENT_PREFIX = "Metadata provenance: "
#: How a provenance comment line of claim strings starts.
CLAIM_COMMENT_PREFIX = "Metadata provenance/2: "

_ENTRY_SEPARATOR = "; "


def _part(field: str, source: str) -> str:
    return (
        f"{escape_provenance_comment_part(field, field=True)}: "
        f"{escape_provenance_comment_part(source)}"
    )


def build_provenance_comment(
    provenance: dict[str, str], outcomes: Sequence[SourceOutcome] = ()
) -> str | None:
    """Return the human-readable comment form: a ``"Metadata provenance:
    ..."`` line of the entries of today's form, then a ``"Metadata
    provenance/2: ..."`` line of the claim strings
    (:class:`~pitloom.core.claim.ClaimText`) and then of *outcomes*, in
    order, each a ``source_outcome`` entry
    (:func:`~pitloom.core.claim.outcome_string`); each line only when it
    has an entry, each part through
    :func:`~pitloom.core.provenance.escape_provenance_comment_part`;
    ``None`` for no entry."""
    old = [_part(f, s) for f, s in provenance.items() if not isinstance(s, ClaimText)]
    new = [_part(f, s) for f, s in provenance.items() if isinstance(s, ClaimText)]
    new += [_part(SOURCE_OUTCOME_KEY, outcome_string(o)) for o in outcomes]
    lines = []
    if old:
        lines.append(provenance_comment_line(old))
    if new:
        lines.append(CLAIM_COMMENT_PREFIX + _ENTRY_SEPARATOR.join(new))
    return "\n".join(lines) or None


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
