# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The strings of a JSON statement Pitloom writes, each at its RFC 6901
pointer, a path of keys until a line shows it, for the credential check.

See also: :mod:`pitloom.export._spdx3_credentials._find` (the walk of the
graph and of the provenance comment).
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

from pitloom.core.claim import (
    FIELDS_SCHEMA_V2,
    SOURCE_OUTCOME_KEY,
    location_text,
    parse_outcome_string,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.core.model_keys import ENRICHED_DATASET_PREFIX
from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import masked_given_path, normalised
from pitloom.export._spdx3_credentials._fields import (
    IDENTIFIER_READING,
    KEY_READING,
    NOTE_MAPS,
    NOTE_READING,
    NOTE_SEPARATOR,
    PITLOOM_SCHEMA_PREFIX,
    Reading,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

__all__ = [
    "KeyPath",
    "Value",
    "as_url",
    "json_nodes",
    "keyed",
    "outcome_values",
    "pointer_text",
    "statement_values",
]

#: Where a value stands: each key and index down to it, as written. Its text
#: is made and masked (:func:`pointer_text`) only for a line.
KeyPath = tuple[str, ...]
#: A value read: where, the text, how it is read, and the other forms of it,
#: each read when none before it holds a credential.
Value = tuple[KeyPath, str, Reading, tuple[str, ...]]


def pointer_text(path: KeyPath) -> str:
    """The RFC 6901 pointer of *path*, each credential in a key masked: the
    masker of the whole line reads no URL whose ``/`` is written ``~1``,
    and no scp-style address behind the pointer's ``/``."""
    pointer = ""
    for key in path:
        shown = _masked_key(key).replace("~", "~0").replace("/", "~1")
        pointer = f"{pointer}/{shown}"
    return pointer


def _masked_key(key: str) -> str:
    """*key* with each credential in it masked, as it is when it holds none;
    of an added dataset's key, ``dataset.<name>``, in the name."""
    name = key.removeprefix(ENRICHED_DATASET_PREFIX)
    for read in _forms(name):
        masked = masked_given_path(read)
        if masked != read:
            return key[: len(key) - len(name)] + masked
    return key


def _forms(name: str) -> tuple[str, str]:
    """The *name* of a dataset, any text of a model card, as a URL
    (:func:`as_url`): as written and with its display escapes written back,
    as the detector reads a value."""
    return as_url(name), as_url(unescape_display_controls_any(name))


def as_url(text: str) -> str:
    """*text* as it is; an address with no scheme (``//u:p@h/d``, one
    separator or more, ``\\`` too, as a client reads them) with one."""
    plain = normalised(text)
    return "https:" + plain if plain.startswith(("/", "\\")) else text


def json_nodes(data: object) -> Iterator[tuple[KeyPath, object]]:
    """Each ``(path, node)`` of *data*, a decoded JSON value, itself first,
    in key order. Iterative: no nesting exhausts the stack (``json.loads``
    bounds the depth)."""
    stack: list[tuple[KeyPath, object]] = [((), data)]
    while stack:
        path, node = stack.pop()
        yield path, node
        if isinstance(node, dict):
            stack.extend(
                ((*path, str(key)), node[key])
                for key in sorted(node, key=str, reverse=True)
            )
        elif isinstance(node, list):
            stack.extend(
                ((*path, str(index)), node[index])
                for index in range(len(node) - 1, -1, -1)
            )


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


def statement_values(statement: str, *, every_string: bool = False) -> Iterator[Value]:
    """Each value of *statement*, a JSON statement Pitloom writes (its
    ``schema`` under :data:`PITLOOM_SCHEMA_PREFIX`): every string in it
    (:func:`_string_parts`) and the name in each key ``dataset.<name>`` of
    its ``field`` map; with *every_string* (a given SBOM), each other key
    too, and a URL or a token anywhere in one, which reading the statement
    as one value would find. Any other statement has none."""
    data = _own_statement(statement)
    if data is None:
        return
    reading = IDENTIFIER_READING if every_string else NOTE_READING
    for path, node in json_nodes(data):
        if isinstance(node, str):
            for at, one in _string_parts(path, node, data["schema"]):
                yield at, one, reading, ()
        for key in sorted(node) if isinstance(node, dict) else ():
            if path == ("field",) and key.startswith(ENRICHED_DATASET_PREFIX):
                name = key.removeprefix(ENRICHED_DATASET_PREFIX)
                yield (*path, key), name, reading, _forms(name)
            elif every_string:
                yield (*path, key), key, KEY_READING, ()


def _string_parts(path: KeyPath, text: str, schema: str) -> list[tuple[KeyPath, str]]:
    """What is read of the string *text* at *path* of a statement of
    *schema*: of a note of an entry of today's form, each note
    (:data:`NOTE_MAPS`; one with a ``|`` of its own in parts too); of a source
    outcome string, each of its values
    (:func:`outcome_values`, as its comment entry is read); else *text*."""
    if path[0] == NOTE_MAPS.get(schema) and path[-1] == "note":
        return [(path, one) for one in text.split(NOTE_SEPARATOR)]
    if schema == FIELDS_SCHEMA_V2 and path[0] == SOURCE_OUTCOME_KEY:
        return list(keyed(path, outcome_values(text)))
    return [(path, text)]


def keyed(
    path: KeyPath, values: Iterable[tuple[str, str]]
) -> Iterator[tuple[KeyPath, str]]:
    """Each ``(key, value)`` of *values* under *path*, a value with no key
    at it."""
    for key, value in values:
        yield (*path, key) if key else path, value
