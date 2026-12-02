# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The human-readable provenance ``comment`` form: its one writer and its
one reader.

See also: :mod:`pitloom.assemble.spdx3.provenance` (which writes it on an
element and re-exports these names), :mod:`pitloom.core.provenance`
(:func:`~pitloom.core.provenance.escape_provenance_comment_part`).
"""

from __future__ import annotations

from collections.abc import Iterable

from pitloom.core.provenance import escape_provenance_comment_part

#: How a provenance comment line starts (:func:`build_provenance_comment`).
PROVENANCE_COMMENT_PREFIX = "Metadata provenance: "


def build_provenance_comment(provenance: dict[str, str]) -> str | None:
    """Return the human-readable ``"Metadata provenance: ..."`` comment form,
    each part through
    :func:`~pitloom.core.provenance.escape_provenance_comment_part`."""
    if not provenance:
        return None
    return provenance_comment_line(
        f"{escape_provenance_comment_part(field, field=True)}: "
        f"{escape_provenance_comment_part(source)}"
        for field, source in provenance.items()
    )


def provenance_comment_line(parts: Iterable[str]) -> str:
    """One comment line of the ``field: source`` *parts* (already escaped):
    the writer :func:`provenance_comment_parts` reads back."""
    return PROVENANCE_COMMENT_PREFIX + "; ".join(parts)


def provenance_comment_parts(line: str) -> list[str] | None:
    """The ``field: source`` parts of one comment *line* written by
    :func:`build_provenance_comment`, or ``None`` for any other line. The
    one reader of that format, as the builder is its one writer."""
    if not line.startswith(PROVENANCE_COMMENT_PREFIX):
        return None
    return line[len(PROVENANCE_COMMENT_PREFIX) :].split("; ")
