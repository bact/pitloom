# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The strings of a JSON statement Pitloom writes, each at its RFC 6901
pointer and with how the detector reads it, for the credential check.

See also: :mod:`pitloom.export._spdx3_credentials._find` (the walk of the
graph and of the provenance comment).
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final

from pitloom.core.claim import (
    FIELDS_SCHEMA_V2,
    SOURCE_OUTCOME_KEY,
    location_text,
    parse_outcome_string,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.core.model_keys import DATASET_KEY, ENRICHED_DATASET_PREFIX
from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import masked_given_path, normalised
from pitloom.export._spdx3_credentials._fields import (
    DATASET_READING,
    NOTE_MAPS,
    NOTE_READING,
    NOTE_SEPARATOR,
    PITLOOM_SCHEMA_PREFIX,
    Reading,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

__all__ = [
    "escape_token",
    "keyed",
    "masked_relative",
    "outcome_values",
    "relative_url",
    "statement_values",
]

#: The scheme a URL without one is read with.
_SCHEME: Final = "https:"


def masked_relative(text: str) -> str:
    """*text*, a value or a key, with each credential in it masked
    (:func:`~pitloom.core.url_masking.masked_given_path`), one that starts
    with ``/`` or ``\\`` read as a URL with no scheme too
    (:func:`relative_url`)."""
    shown = masked_given_path(text)
    url = relative_url(shown)
    if url is None:
        return shown
    masked = masked_given_path(url)
    return shown if masked == url else masked.removeprefix(_SCHEME)


def relative_url(text: str) -> str | None:
    """*text* as the URL it is relative to a scheme (``//u:p@h/d``, one
    separator or more, ``\\`` too, as a client reads them), with one;
    ``None`` when it starts with no separator."""
    plain = normalised(text)
    return _SCHEME + plain if plain.startswith(("/", "\\")) else None


def escape_token(token: str) -> str:
    """*token*, a key, as an RFC 6901 reference token, each credential in
    it masked first (:func:`masked_relative`, its display escapes written back
    too, as the detector reads a value; of an added dataset's key,
    ``dataset.<name>``, in the name): the masker of the whole line reads no
    URL whose ``/`` is written ``~1``, and no scp-style address behind the
    pointer's ``/``."""
    head = ""
    if token.startswith(ENRICHED_DATASET_PREFIX):
        head = ENRICHED_DATASET_PREFIX
    shown = masked_relative(token.removeprefix(head))
    plain = unescape_display_controls_any(shown)
    masked = masked_relative(plain)
    shown = head + (shown if masked == plain else masked)
    return shown.replace("~", "~0").replace("/", "~1")


def _split_notes(note: object) -> list[str]:
    """Each note of *note*, a ``note`` value of a parsed provenance string:
    :func:`~pitloom.core.provenance.parse_provenance_value` joins several
    with ``" | "`` (two declared requirements of one dependency). A note
    that held a ``|`` of its own (written ``\\u007c``, read back as ``|``)
    is split there too, in the annotation's ``note`` and in the comment's
    alike. Not a string: none."""
    return note.split(NOTE_SEPARATOR) if isinstance(note, str) else []


def _json_strings(data: object) -> Iterator[tuple[str, str]]:
    """Each ``(pointer, string)`` of *data*, a decoded JSON value: every
    string in it, in key order, at its RFC 6901 pointer. Iterative: no
    nesting exhausts the stack (``json.loads`` bounds the depth)."""
    stack: list[tuple[str, object]] = [("", data)]
    while stack:
        pointer, node = stack.pop()
        if isinstance(node, dict):
            stack.extend(
                (f"{pointer}/{escape_token(str(key))}", node[key])
                for key in sorted(node, key=str, reverse=True)
            )
        elif isinstance(node, list):
            stack.extend(
                (f"{pointer}/{index}", node[index])
                for index in range(len(node) - 1, -1, -1)
            )
        elif isinstance(node, str):
            yield pointer, node


def outcome_values(text: str) -> list[tuple[str, str]]:
    """The ``(key, value)`` of a source outcome string *text*, each key
    lower-cased as a claim record's, in key order; of a string that names
    no outcome, each segment ``Key: value`` as written, one with no key
    under the key ``""`` (read all the same)."""
    found = parse_outcome_string(text).outcome
    if found is None:
        return _segment_values(text)
    source = found.source
    values = {
        "container": source.container,
        "kind": source.kind,
        "listed": source.listed,
        "location": location_text(source.location),
        "note": found.note,
        "outcome": found.outcome,
        "reason": found.reason,
        "source": source.label,
    }
    pairs: list[tuple[str, str]] = []
    for key, value in values.items():
        if value is not None:
            pairs.append((key, value))
    return pairs


def _segment_values(text: str) -> list[tuple[str, str]]:
    """Each segment ``Key: value`` of *text* as ``(key, value)``, the key
    lower-cased; a segment with no key under the key ``""``."""
    pairs: list[tuple[str, str]] = []
    for part in text.split(" | "):
        key, sep, value = part.partition(": ")
        if sep:
            pairs.append((key.lower(), value))
        else:
            pairs.append(("", part))
    return pairs


def _own_statement(statement: str) -> dict[str, Any] | None:
    """The JSON object *statement*, when Pitloom writes its ``schema``."""
    try:
        data = json.loads(statement)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    schema = data.get("schema") if isinstance(data, dict) else None
    if not isinstance(schema, str) or not schema.startswith(PITLOOM_SCHEMA_PREFIX):
        return None
    return dict(data)


def statement_values(statement: str) -> Iterator[tuple[str, str, Reading]]:
    """Each ``(pointer, value, reading)`` of *statement*, a JSON statement Pitloom
    writes (its ``schema`` under :data:`PITLOOM_SCHEMA_PREFIX`): every
    string in it (of a ``fields/2`` statement, both maps and
    ``source_outcome``), a note of an entry of today's form split into its
    notes (:data:`NOTE_MAPS`), a source outcome string into its values
    (:func:`outcome_values`, as its comment entry is read), and the name in
    the key of each added dataset (:func:`_dataset_names`). Any other
    statement has none."""
    data = _own_statement(statement)
    if data is None:
        return
    schema = data["schema"]
    notes = NOTE_MAPS.get(schema)
    outcomes = None
    if schema == FIELDS_SCHEMA_V2:
        outcomes = f"/{SOURCE_OUTCOME_KEY}/"
    for pointer, value in _json_strings(data):
        if notes and pointer.startswith(notes) and pointer.endswith("/note"):
            for one in _split_notes(value):
                yield f"/statement{pointer}", one, NOTE_READING
        elif outcomes and pointer.startswith(outcomes):
            for at, one in keyed(f"/statement{pointer}", outcome_values(value)):
                yield at, one, NOTE_READING
        else:
            reading = DATASET_READING if _is_dataset_value(pointer) else NOTE_READING
            yield f"/statement{pointer}", value, reading
    for pointer, name in _dataset_names(data):
        yield f"/statement{pointer}", name, DATASET_READING


def _is_dataset_value(pointer: str) -> bool:
    """Whether *pointer*, into a ``fields`` or an enrichment statement, is
    of the ``value`` of a claim of a dataset (``dataset``,
    ``dataset.<name>``)."""
    _, part, *rest = pointer.split("/")
    return (
        part == "field"
        and len(rest) > 1
        and rest[-1] == "value"
        and (rest[0] == DATASET_KEY or rest[0].startswith(ENRICHED_DATASET_PREFIX))
    )


def _dataset_names(data: dict[str, Any]) -> Iterator[tuple[str, str]]:
    """The ``(pointer, name)`` of each key ``dataset.<name>`` of the
    ``field`` map of *data*, a statement."""
    fields = data.get("field")
    for key in sorted(fields) if isinstance(fields, dict) else ():
        if key.startswith(ENRICHED_DATASET_PREFIX):
            name = key.removeprefix(ENRICHED_DATASET_PREFIX)
            yield f"/field/{escape_token(key)}", name


def keyed(pointer: str, values: Iterable[tuple[str, str]]) -> Iterator[tuple[str, str]]:
    """Each ``(key, value)`` of *values* at ``<pointer>/<key>``, a value
    with no key at *pointer*."""
    for key, value in values:
        if key:
            yield f"{pointer}/{escape_token(key)}", value
        else:
            yield pointer, value
