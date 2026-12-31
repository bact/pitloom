# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The strings of a JSON statement Pitloom writes, each at its place, for the
credential check.

See also: :mod:`pitloom.export._spdx3_credentials._places` (a place) and
:mod:`pitloom.export._spdx3_credentials._find` (the walk of the graph and of
the provenance comment).
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any

from pitloom.core.claim import (
    CONFLICT_SCHEMA,
    FIELDS_SCHEMA,
    SOURCE_OUTCOME_KEY,
    location_text,
    parse_outcome_string,
)
from pitloom.core.claim.class_problems import is_class_segment
from pitloom.core.internal_error import reraise_internal
from pitloom.core.model_keys import ENRICHED_DATASET_PREFIX
from pitloom.core.provenance import unescape_provenance_value
from pitloom.core.unkept_params import undo_escapes
from pitloom.core.url_masking import without_separator_spaces, without_url_spaces
from pitloom.export._spdx3_credentials._fields import (
    COPIED_SCHEMA_PREFIXES,
    COPYING_SCHEMA_PREFIXES,
    IDENTIFIER_READING,
    KEY_READING,
    NOTE_READING,
    NOTE_SEPARATOR,
    PITLOOM_SCHEMA_PREFIX,
    PROSE_READING,
    STATEMENT_TEXT_READING,
    TEXT_READING,
    TOKEN_READING,
    KeyPath,
    Reading,
    claim_text_reading,
    with_tokens,
)
from pitloom.export._spdx3_credentials._hit import read_hit
from pitloom.export._spdx3_credentials._places import At, Paths, json_nodes, url_forms

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

__all__ = [
    "Value",
    "keyed",
    "outcome_values",
    "statement_values",
]


#: A value read: where, the text, how it is read, and the other forms of it,
#: each read when none before it holds a credential.
Value = tuple[At, str, Reading, tuple[str, ...]]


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
    # As written, each one: not derived, and a value here may hold anything.
    for part in text.split(" | "):
        if is_class_segment(part):
            written = part.partition("Reason-Class")[2].removeprefix(":").strip()
            pairs.append(("reason_class", written))
    return sorted(pairs, key=lambda pair: pair[0])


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


#: :func:`_strength` of a credential that is not weak.
_STRONG = 2


#: The address of :data:`PITLOOM_SCHEMA_PREFIX` standing as the value of a
#: ``schema`` key, in text that cannot be read as JSON: loose about quotes,
#: spaces and the marks between (no two parts share a character, so the search
#: stays linear).
_SCHEMA_RE = re.compile(
    r"""schema[\s"'\\:=]*(?:https?:)?/*"""
    + re.escape(PITLOOM_SCHEMA_PREFIX.partition("//")[2]),
    re.IGNORECASE,
)
#: A part of a word of free text: between quotes, markup and line-end escapes.
_PART_RE = re.compile(r"""(?:(?!\\[nrtbf])[^\s"'`<>])+""")


def read_statement(
    statement: str,
) -> tuple[dict[str, Any], list[object]] | str | None:
    """The JSON object *statement*, when Pitloom writes its
    ``schema`` (:data:`PITLOOM_SCHEMA_PREFIX`), and
    each value in it that a later one of the same key hides: a JSON reader
    may keep either, and the statement is written with both.

    One that this reader fails on (a BOM, cut short, too deep, too long a
    number) and whose ``schema`` key, escaped or not, is followed by such an
    address (:data:`_SCHEMA_RE`) is *statement* itself. No second
    parse decides it, since one that needs less of the stack may
    succeed where this one failed."""
    hidden: list[object] = []

    def made(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        found = dict(pairs)
        if len(found) != len(pairs):
            last = {key: index for index, (key, _) in enumerate(pairs)}
            hidden.extend(v for i, (key, v) in enumerate(pairs) if last[key] != i)
        return found

    try:
        data = json.loads(statement, object_pairs_hook=made)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        named = _SCHEMA_RE.search(undo_escapes(statement))
        return statement if named else None
    schema = data.get("schema") if isinstance(data, dict) else None
    if not isinstance(schema, str) or not schema.startswith(PITLOOM_SCHEMA_PREFIX):
        return None
    return dict(data), hidden


def statement_values(
    statement: str, at: At, *, every_string: bool = False
) -> Iterator[Value]:
    """Each value of *statement*, a JSON statement Pitloom writes
    (its ``schema`` under :data:`PITLOOM_SCHEMA_PREFIX`), at *at*
    (:func:`_read_values`, *every_string* as there). Of one that cannot be
    read, :func:`_unread_values`. Any other statement has none."""
    own = read_statement(statement)
    if own is None:
        return
    if isinstance(own, str):
        yield from _unread_values(own, at)
        return
    data, hidden = own
    yield from _read_values(data, hidden, at, every_string)


def _read_values(
    data: dict[str, Any], hidden: list[object], at: At, every_string: bool
) -> Iterator[Value]:
    """Each value of the statement *data* at *at*: every string in it
    (:func:`_string_parts`) and the name in each key ``dataset.<name>`` of
    its ``field`` map; with *every_string*, each other key too, and a URL or
    a token anywhere in one, which reading the statement as one value would
    find. Without it, an access token is told in each but copied text
    (:attr:`~pitloom.export._spdx3_credentials._fields.KeyPath.copied`, and
    all of the metadata of a model). What a repeated key hides (*hidden*;
    Pitloom writes none) is read so in any SBOM, at the statement: no pointer
    names it."""
    schema = data["schema"]
    own = not every_string and not schema.startswith(COPIED_SCHEMA_PREFIXES)
    yield from _key_values(data, at, "", every_string, own)
    paths = Paths(at, used=not every_string)
    for top in sorted(data):
        for place, node in json_nodes(data[top], At(at, top)):
            if isinstance(node, str):
                reading = (
                    IDENTIFIER_READING
                    if every_string
                    else _string_reading(place, paths, node, schema, own)
                )
                parts = _string_parts(place, node, top, schema)
                yield from ((part, one, reading, ()) for part, one in parts)
                continue
            paths.add(place, node)
            if isinstance(node, dict):
                named = top if place.parent is at else ""
                yield from _key_values(node, place, named, every_string, own)
    for value in hidden:
        yield from _hidden_values(value, at)


def _string_reading(
    place: At, paths: Paths, text: str, schema: str, own: bool
) -> Reading:
    """:func:`_text_reading` of the string at *place*, with an access token
    told too in a string of an *own* statement that is no copy."""
    path = paths.of(place)
    reading = _text_reading(path, paths.is_value_key, text, schema)
    return with_tokens(reading) if own and not path.copied else reading


def _text_reading(
    path: KeyPath, value_key: Callable[[str], bool], text: str, schema: str
) -> Reading:
    """How the string *text* at *path* of a statement of *schema* is read: in
    one that copies text of a source (:data:`COPYING_SCHEMA_PREFIXES`), as prose but
    where the nearest key, an index of a list passed over, holds a name, a
    version or a link (*value_key*,
    :func:`~pitloom.export._spdx3_credentials._fields.is_value_key`). A
    conflict record is prose throughout: each URL in it is masked before it
    is written. So is what a claim holds of a field whose value is prose
    (:data:`FREE_TEXT_RECORD_FIELDS`: a licence's text), but a licence of one line
    (:func:`~pitloom.export._spdx3_credentials._fields.claim_text_reading`)."""
    if path.prose:
        return claim_text_reading(path.prose, text)
    if schema.startswith(COPYING_SCHEMA_PREFIXES) and (
        schema == CONFLICT_SCHEMA or not value_key(path.last)
    ):
        return PROSE_READING
    return NOTE_READING


def _unread_values(statement: str, at: At) -> Iterator[Value]:
    """What is read of a statement that cannot be read, at the
    statement: all of it as free text, its escapes undone first and then as
    written. Each part of a word is read, then a word, and last the whole,
    only where it holds a stronger credential than its parts show, so one
    URL is one finding. Each distinct text is read once."""
    # A URL parser deletes a tab, CR or LF, which would split the URL here.
    statement = without_url_spaces(without_separator_spaces(statement))
    strengths: dict[str, int] = {}

    def strength(text: str) -> int:
        if text not in strengths:
            strengths[text] = _strength(text, STATEMENT_TEXT_READING)
        return strengths[text]

    def read(text: str, shown: int) -> Iterator[Value]:
        """*text*, when it may show more than its parts do (*shown*)."""
        if shown < _STRONG and strength(text) > shown:
            yield at, text, STATEMENT_TEXT_READING, ()

    def parts_of(one: str) -> Iterator[Value]:
        """The parts of *one*, a word, then *one*."""
        parts = dict.fromkeys(_PART_RE.findall(one))
        for part in parts:
            if part not in strengths and strength(part):
                yield at, part, STATEMENT_TEXT_READING, ()
        if one not in parts:
            yield from read(one, max((strengths[p] for p in parts), default=0))

    def shown_by(text: str) -> int:
        """The strongest credential read in *text*, a word, or its parts."""
        parts = [strengths.get(p, 0) for p in _PART_RE.findall(text)]
        return max(strengths.get(text, 0), *parts, 0)

    best = 0
    for word in dict.fromkeys(statement.split()):
        plain = without_url_spaces(undo_escapes(word))
        for one in plain.split():
            yield from parts_of(one)
        found = max((shown_by(one) for one in plain.split()), default=0)
        if plain != word:
            yield from read(word, found)
            found = max(found, strengths.get(word, 0))
        best = max(best, found)
    yield from read(statement, best)


def _hidden_values(hidden: object, at: At) -> Iterator[Value]:
    """Each string (:func:`_hidden_parts`) and key of *hidden*, a value a
    repeated key of the statement at *at* hides."""
    for _, node in json_nodes(hidden, at):
        if isinstance(node, str):
            yield from ((at, *part, ()) for part in _hidden_parts(node))
        elif isinstance(node, dict):
            for _, key, reading, others in _key_values(node, at, "field", True):
                yield at, key, reading, others


def _hidden_parts(text: str) -> list[tuple[str, Reading]]:
    """What is read of the hidden string *text*, which may be a note, joined
    notes or a source outcome string: of each part ``Key: value`` or note,
    the value, and the part or its key; *text* whole only when it holds what
    no part does, so one secret is one finding."""
    found: list[tuple[str, Reading]] = []
    for part in text.split(NOTE_SEPARATOR):
        key, sep, value = part.partition(": ")
        if not sep:
            found.append((part, IDENTIFIER_READING))
            continue
        found.append((value, IDENTIFIER_READING))
        whole, alone = (part, PROSE_READING), (key, IDENTIFIER_READING)
        found.append(whole if _strength(*whole) >= _strength(*alone) else alone)
    whole = (text, PROSE_READING)
    if _strength(*whole) > max(_strength(*one) for one in found):
        found.append(whole)
    return found


def _strength(text: str, reading: Reading) -> int:
    """How strong a credential *text* holds, read as *reading*: 0 for none,
    1 for a weak one, 2."""
    hit = read_hit(text, reading)
    if hit is None:
        return 0
    return 1 if hit[1].weak else 2


def _key_values(
    node: dict[str, Any], at: At, top: str, every_string: bool, own: bool = False
) -> Iterator[Value]:
    """What is read of the keys of the object *node* at *at*, its key *top*
    of the statement (``""``: deeper, or the statement itself); *own*: of a
    statement that is no copy, an access token too, at the object: the
    pointer of the key would show the text around it."""
    for key in sorted(node):
        if top == "field" and key.startswith(ENRICHED_DATASET_PREFIX):
            name = key.removeprefix(ENRICHED_DATASET_PREFIX)
            reading = IDENTIFIER_READING if every_string else NOTE_READING
            yield At(at, key), name, reading, url_forms(name)
        else:
            reading = KEY_READING if every_string else TEXT_READING
            name = key
            yield At(at, key), key, reading, ()
        if own:
            yield at, name, TOKEN_READING, ()


def _string_parts(at: At, text: str, top: str, schema: str) -> list[tuple[At, str]]:
    """What is read of the string *text* at *at*, under the key *top* of a
    statement of *schema*: of a source outcome string, each of its values
    (:func:`outcome_values`, as its comment entry is read) and
    the rest of its segments; else *text*."""
    if schema == FIELDS_SCHEMA and top == SOURCE_OUTCOME_KEY:
        values = outcome_values(text)
        rest = _unread_segments(text, values)
        return [*keyed(at, values), *((at, one) for one in rest)]
    return [(at, text)]


def _unread_segments(text: str, values: list[tuple[str, str]]) -> list[str]:
    """What *values*, those read of the source outcome string *text*, do not
    state of its segments: the value of a key no outcome has or of one given
    twice, and a key that is no word; each apart, so the line of one shows
    nothing of the other."""
    read = {value for _, value in values}
    rest = []
    for part in text.split(NOTE_SEPARATOR):
        key, _, value = part.partition(": ")
        if not key.isalpha():
            rest.append(key)
        if not {value, unescape_provenance_value(value)} & read:
            rest.append(value)
    return rest


def keyed(at: At, values: Iterable[tuple[str, str]]) -> Iterator[tuple[At, str]]:
    """Each ``(key, value)`` of *values* under *at*, a value with no key
    at it."""
    for key, value in values:
        yield At(at, key) if key else at, value
