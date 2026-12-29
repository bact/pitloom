# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What Pitloom 0.25.2 and earlier wrote in an SBOM, read for the credential
check only.

A given or merged SBOM may hold it: a statement whose ``schema`` is under
:data:`EARLIER_SCHEMA_PREFIX`, and the :data:`PROVENANCE_COMMENT_PREFIX`
comment line, whose sources are strings ``"Source: X | Field: Y"``. A value
in either is checked and masked as one of today's is; nothing else in
Pitloom reads them, and none is ever written.

See also: :mod:`pitloom.export._spdx3_credentials._find` (the comment line)
and :mod:`pitloom.export._spdx3_credentials._statements` (the statements).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Final

from pitloom.core.provenance import unescape_provenance_value

__all__ = [
    "EARLIER_SCHEMA_PREFIX",
    "NOTE_MAPS",
    "PROVENANCE_COMMENT_PREFIX",
    "parse_provenance_value",
    "provenance_notes",
]

#: How every ``schema`` of a JSON statement of an earlier release starts.
EARLIER_SCHEMA_PREFIX: Final = "https://pitloom.dev/"
#: The field provenance statement of an earlier release, with the key of its
#: map of entries, whose notes are joined.
NOTE_MAPS: Final[dict[str, str]] = {
    f"{EARLIER_SCHEMA_PREFIX}provenance/fields/1": "fields",
}
#: How the provenance comment line of an earlier release starts.
PROVENANCE_COMMENT_PREFIX: Final = "Metadata provenance: "

#: The key a segment's value is read under, where it is not the segment's
#: own, lower-cased.
_KEY_MAP: Final[dict[str, str]] = {"field": "location"}
_NOTE_KEY: Final = "note"
#: Every key of a segment, lower-cased; with the numbered keys, the closed
#: set no free text can extend.
_KNOWN_KEYS: Final[frozenset[str]] = frozenset(
    {
        "deprecated-license-id",
        "evidence",
        "field",
        "file",
        "method",
        "normalized-from",
        _NOTE_KEY,
        "package",
        "reason",
        "role",
        "rule",
        "source",
        "tool",
        "value",
    }
)
#: The numbered keys of a licence value's resolution steps
#: (``Resolution-1``, ``Expansion-1``), lower-cased.
_NUMBERED_KEY: Final = re.compile(r"(?:resolution|expansion)-[1-9][0-9]*")


def _is_known_key(key: str) -> bool:
    """Whether *key*, lower-cased, is a key of a segment (:data:`_KNOWN_KEYS`,
    a numbered ``resolution-<n>``)."""
    return key in _KNOWN_KEYS or bool(_NUMBERED_KEY.fullmatch(key))


def _segments(value: str) -> Iterator[tuple[str | None, str]]:
    """Each segment of *value*, a provenance string, split on ``|`` first
    and only then read: ``(key, value as written)`` for a known key
    (lower-cased, :func:`_is_known_key`), ``(None, note as written)`` for a
    note (any other segment, or a ``Note:`` segment's value). An escaped
    ``|`` (``\\u007c``) is no separator, so a note may end or start with
    one."""
    for raw in value.split("|"):
        segment = raw.strip()
        if not segment:
            continue
        key, sep, val = segment.partition(":")
        key = key.strip().lower()
        if not sep or not _is_known_key(key):
            yield None, segment
        elif key == _NOTE_KEY:
            yield None, val.strip()
        else:
            yield key, val.strip()


def parse_provenance_value(value: str, *, unescape: bool = True) -> dict[str, str]:
    """Parse ``"Source: X | Field: Y"`` into a structured dict.

    A segment is ``Key: value`` only for a known key (:func:`_is_known_key`),
    case-insensitive; any other segment, ``:`` or not, is a note, as is the
    value of a ``Note:`` segment. The notes, in order, are joined by
    ``" | "`` into ``note`` (:func:`provenance_notes` gives them apart).
    Each value and note comes back with its escapes undone
    (:func:`~pitloom.core.provenance.unescape_provenance_value`), but for a
    display control; with *unescape* false, as written (0.25.2 escaped no
    backslash). The string is split first,
    each segment read after."""
    read = unescape_provenance_value if unescape else str
    parsed: dict[str, str] = {}
    notes: list[str] = []
    for key, val in _segments(value):
        if key is None:
            notes.append(read(val))
        else:
            parsed[_KEY_MAP.get(key, key)] = read(val)
    if notes:
        parsed[_NOTE_KEY] = " | ".join(notes)
    return parsed


def provenance_notes(value: str, *, unescape: bool = True) -> list[str]:
    """The notes of *value*, a provenance string, in order, each read on
    its own (with *unescape* false, as written): a note that held a ``|``
    of its own stays one note, which the ``note`` of
    :func:`parse_provenance_value`, joined, cannot show."""
    read = unescape_provenance_value if unescape else str
    return [read(val) for key, val in _segments(value) if key is None]
