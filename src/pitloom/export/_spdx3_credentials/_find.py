# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The walk of an SBOM graph for the values that hold a credential
(:mod:`pitloom.export._spdx3_credentials`): each read field of each
element, each string of a JSON statement Pitloom writes and each segment of
its provenance comment, at its RFC 6901 pointer.

See also: :mod:`pitloom.export._spdx3_credentials._fields` (what is read)
and :mod:`pitloom.export._spdx3_credentials._check` (the check that warns
or refuses).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from pitloom.core.claim import (
    FIELDS_SCHEMA_V2,
    SOURCE_OUTCOME_KEY,
    claim_record,
    location_text,
    parse_claim_string,
    parse_outcome_string,
)
from pitloom.core.credential_policy import fingerprint
from pitloom.core.internal_error import reraise_internal
from pitloom.core.provenance import (
    parse_provenance_value,
    provenance_notes,
    unescape_provenance_comment_part,
    unescape_provenance_value,
)
from pitloom.core.unkept_params import shown_masked
from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import find_url_credentials, masked_given_path
from pitloom.export._spdx3_credentials._fields import (
    CLAIM_COMMENT_PREFIX,
    ENTRY_SEPARATOR,
    FIELD_SEPARATOR,
    JSON_CONTENT_TYPE,
    NOTE_MAPS,
    NOTE_READING,
    NOTE_SEPARATOR,
    PITLOOM_SCHEMA_PREFIX,
    PROVENANCE_COMMENT_PREFIX,
    SOURCE_OUTCOME_COMMENT_PREFIX,
    URL_FIELDS,
    URL_READING,
    Reading,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from pitloom.core.url_masking import Finding

__all__ = ["GraphFinding", "element_name", "find_graph_credentials", "graph_strings"]


@dataclass(frozen=True)
class GraphFinding:
    """A credential found in a URL-typed value of a graph: the first place
    it stands. Its ``repr`` shows no credential."""

    #: The spdxId (or ``@id``) of the element holding it, masked.
    element: str
    #: Where in that element (RFC 6901); for a statement or provenance
    #: comment, on into the statement's JSON (``/statement/metadata/<key>``)
    #: or the comment's provenance entry (``/comment/<field>/note``): the
    #: last part names no JSON value of the element.
    pointer: str
    #: :func:`pitloom.core.credential_policy.fingerprint` of the whole value.
    fingerprint: str
    #: The detector's finding: the first one not weak, else the first.
    finding: Finding
    #: The whole value as written: it holds the credential, so it is never
    #: printed.
    value: str = field(repr=False)
    #: The value as the detector read it (a display escape written
    #: back): what a line shows, masked,
    #: so the masker sees what the detector saw. *value* when the same.
    read: str = field(default="", repr=False)

    @property
    def shown(self) -> str:
        """What a line names the value by, before masking."""
        return self.read or self.value


#: A value of a comment entry: its key, the value read back and the same
#: value as written (``None`` when the two are alike).
_Read = tuple[str, str, "str | None"]
#: A value read: its pointer, the value read back, how it is read, the
#: value as written.
_Value = tuple[str, str, Reading, "str | None"]


def _escape(token: str) -> str:
    """*token*, a key, as an RFC 6901 reference token. One that escaping
    changes is masked first (:func:`~pitloom.core.url_masking.masked_given_path`):
    a key that is a URL (an artifact metadata key, a field name) shows no
    credential once its ``/`` is written ``~1``, which the masker of the
    whole line no longer reads as a URL's. Any other key is masked with the
    line."""
    if "/" not in token and "~" not in token:
        return token
    return masked_given_path(token).replace("~", "~0").replace("/", "~1")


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
                (f"{pointer}/{_escape(str(key))}", node[key])
                for key in sorted(node, key=str, reverse=True)
            )
        elif isinstance(node, list):
            stack.extend(
                (f"{pointer}/{index}", node[index])
                for index in range(len(node) - 1, -1, -1)
            )
        elif isinstance(node, str):
            yield pointer, node


def _outcome_values(text: str) -> list[tuple[str, str]]:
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


def _parsed_statement(statement: str) -> tuple[object, list[object]]:
    """The decoded JSON *statement* (``None``: not JSON), and each value in
    it that a later one of the same key hides: a JSON reader may keep
    either, and the SBOM holds the statement with both."""
    hidden: list[object] = []

    def made(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        found = dict(pairs)
        if len(found) != len(pairs):
            last = {key: index for index, (key, _) in enumerate(pairs)}
            hidden.extend(v for i, (key, v) in enumerate(pairs) if last[key] != i)
        return found

    try:
        return json.loads(statement, object_pairs_hook=made), hidden
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None, []


def _statement_values(statement: str) -> Iterator[tuple[str, str]]:
    """Each ``(pointer, value)`` of *statement*, a JSON statement Pitloom
    writes (its ``schema`` under :data:`PITLOOM_SCHEMA_PREFIX`): every
    string in it (of a ``fields/2`` statement, both maps and
    ``source_outcome``), a note of an entry of today's form split into its
    notes (:data:`NOTE_MAPS`), a source outcome string into its values
    (:func:`_outcome_values`, as its comment entry is read). A string that
    a repeated key hides (Pitloom writes none) is at ``/statement``, whole
    and in parts: no pointer names it, nor what it is of. Any other
    statement, by its last ``schema``, has none."""
    data, hidden = _parsed_statement(statement)
    if not isinstance(data, dict):
        return
    schema = data.get("schema")
    if not isinstance(schema, str) or not schema.startswith(PITLOOM_SCHEMA_PREFIX):
        return
    notes = NOTE_MAPS.get(schema)
    outcomes = None
    if schema == FIELDS_SCHEMA_V2:
        outcomes = f"/{SOURCE_OUTCOME_KEY}/"
    for pointer, value in _json_strings(data):
        if notes and pointer.startswith(notes) and pointer.endswith("/note"):
            for one in _split_notes(value):
                yield f"/statement{pointer}", one
        elif outcomes and pointer.startswith(outcomes):
            yield from _keyed(f"/statement{pointer}", _outcome_values(value))
        else:
            yield f"/statement{pointer}", value
    for _, value in _json_strings(hidden):
        parts = [one for _, one in _segment_values(value)]
        for one in dict.fromkeys((value, *_split_notes(value), *parts)):
            yield "/statement", one


def _keyed(
    pointer: str, values: Iterable[tuple[str, str]]
) -> Iterator[tuple[str, str]]:
    """Each ``(key, value)`` of *values* at ``<pointer>/<key>``, a value
    with no key at *pointer*."""
    for key, value in values:
        if key:
            yield f"{pointer}/{_escape(key)}", value
        else:
            yield pointer, value


def _entry_values(source: str, claims: bool) -> list[_Read]:
    """The ``(key, value, as written)`` of one comment entry's *source*
    (its escapes undone), by key: a claim string's as the annotation's record
    holds them (:func:`pitloom.core.claim.claim_record`, a list one value
    per item, an object of ``agrees`` one per value it holds), else
    :func:`_today_values`. A claim string's backslash every version
    escapes, so it is read back only."""
    text = unescape_provenance_comment_part(source)
    if claims:
        record = claim_record(parse_claim_string(text, field="").claim)
        found: list[_Read] = []
        for key in sorted(record):
            value = record[key]
            items = value if isinstance(value, list) else [value]
            for item in items:
                if isinstance(item, str):
                    found.append((key, item, None))
                    continue
                found += [(key, part, None) for part in item.values()]
        return found
    return _today_values(text)


def _today_values(text: str) -> list[_Read]:
    """:func:`_entry_values` of an entry *text* of today's form: each value,
    a note each, read back and as written, the two from one segment of the
    string (split first, each read after:
    :func:`~pitloom.core.provenance.provenance_notes`). A line an earlier
    Pitloom wrote escaped no backslash, so its value that holds the six
    characters of an escape (``\\u0020``) means them: a value as written is
    read when the value read back holds no credential
    (:func:`find_graph_credentials`). No value is read joined to another."""
    parsed = parse_provenance_value(text)
    plain = "\\" not in text  # no escape: as written is as read back
    written = parsed if plain else parse_provenance_value(text, unescape=False)
    found: list[_Read] = []
    for key in sorted(parsed):
        if key != "note":
            pairs = [(parsed[key], written[key])]
        elif plain:
            pairs = [(w, w) for w in provenance_notes(text, unescape=False)]
        else:
            pairs = [
                (unescape_provenance_value(w), w)
                for w in provenance_notes(text, unescape=False)
            ]
        # A note given twice is read once: it has one place and one text.
        found += [(key, r, None if w == r else w) for r, w in dict.fromkeys(pairs)]
    return found


def _comment_values(comment: str) -> Iterator[_Read]:
    """Each ``(pointer, value)`` of *comment*: of each line that is
    Pitloom's provenance comment of either form
    (:data:`PROVENANCE_COMMENT_PREFIX`, :data:`CLAIM_COMMENT_PREFIX`), each
    entry's segments, read from its source as the annotation's entry is
    (:func:`_entry_values`: the same values, so the same fingerprints; the
    notes of today's form split), the pointer ``/<field>/<key>`` below the
    comment's; of each source outcome's line
    (:data:`SOURCE_OUTCOME_COMMENT_PREFIX`), its values as its statement's
    string is read (:func:`_outcome_values`), the pointer
    ``/source_outcome/<n>/<key>``, *n* its place among the comment's
    outcome lines from 0, as in the statement's list
    (``/source_outcome/<n>`` for a segment with no key). Any other line is
    prose, not read. A value cannot
    forge an entry or a segment: the builders write its ``|`` as
    ``\\u007c`` and a backslash as two
    (:func:`~pitloom.core.provenance.sanitize_provenance_text`), the
    comment writer its ``;``, CR and LF escaped. The comment's reader
    passes an escaped backslash over before it undoes ``\\u003b``, so a
    source holding the literal text of that escape reads back as those six
    characters, the annotation's value (one fingerprint). Each value of
    today's form comes with its text as written (:func:`_entry_values`),
    read too."""
    outcomes = 0
    for line in comment.split("\n"):
        if line.startswith(SOURCE_OUTCOME_COMMENT_PREFIX):
            text = line[len(SOURCE_OUTCOME_COMMENT_PREFIX) :]
            at = f"/{SOURCE_OUTCOME_KEY}/{outcomes}"
            outcomes += 1
            for pointer, value in _keyed(at, _outcome_values(text)):
                yield pointer, value, None
            continue
        claims = line.startswith(CLAIM_COMMENT_PREFIX)
        prefix = CLAIM_COMMENT_PREFIX if claims else PROVENANCE_COMMENT_PREFIX
        if not line.startswith(prefix):
            continue
        for entry in line[len(prefix) :].split(ENTRY_SEPARATOR):
            yield from _entry_pointers(entry, claims)


def _entry_pointers(entry: str, claims: bool) -> Iterator[_Read]:
    """The ``(pointer, value)`` of one comment *entry* of a line of claim
    strings (*claims*) or of today's form."""
    name, sep, source = entry.partition(FIELD_SEPARATOR)
    if not sep:
        return
    at = _escape(unescape_provenance_comment_part(name, field=True))
    for key, value, written in _entry_values(source, claims):
        yield f"/{at}/{_escape(key)}" if key else f"/{at}", value, written


def _values(element: dict[str, Any], every_string: bool) -> Iterator[_Value]:
    """Each ``(pointer, value, reading, as written)`` of *element* read
    (*as written*: :func:`_entry_values`; ``None`` but for a comment value
    of today's form whose text as written differs), in key order
    (as the output writes it); with *every_string*, each other string of
    it too, as a URL field (:func:`check_graph_credentials`). Iterative: a
    merged document's nesting cannot exhaust the stack."""
    stack: list[tuple[str, str, Any, dict[str, Any]]] = [("", "", element, {})]
    while stack:
        pointer, key, node, parent = stack.pop()
        if isinstance(node, dict):
            stack.extend(
                (f"{pointer}/{_escape(k)}", k, node[k], node)
                for k in sorted(node, reverse=True)
            )
        elif isinstance(node, list):
            stack.extend(
                (f"{pointer}/{index}", key, node[index], parent)
                for index in range(len(node) - 1, -1, -1)
            )
        elif isinstance(node, str):
            yield from _string_values(pointer, key, node, parent)
            if every_string and key not in URL_FIELDS:
                yield pointer, node, URL_READING, None


def _string_values(
    pointer: str, key: str, node: str, parent: dict[str, Any]
) -> Iterator[_Value]:
    """The values :func:`_values` reads in the string *node* of *key* at
    *pointer*, *parent* the object holding it."""
    if key in URL_FIELDS:
        yield pointer, node, URL_FIELDS[key], None
    elif key == "statement" and parent.get("contentType") == JSON_CONTENT_TYPE:
        for at, value in _statement_values(node):
            yield at, value, NOTE_READING, None
    elif key == "comment":
        for at, value, written in _comment_values(node):
            yield f"{pointer}{at}", value, NOTE_READING, written


def graph_strings(graph: list[dict[str, Any]]) -> Iterator[str]:
    """Every string of *graph*, in graph order: each string value of each
    element as written (a description, a name and other prose included),
    and each value read back in a statement Pitloom writes or in its
    provenance comment (:func:`_values`)."""
    for element in graph:
        for _, value, _, _ in _values(element, True):
            yield value


def element_name(element: dict[str, Any]) -> str:
    """*element*'s id, masked; for one without, its type."""
    name = element.get("spdxId") or element.get("@id")
    if not name and "@context" in element:
        return "(the document's top level)"
    if not name:
        kind = element.get("type") or "an element"
        return shown_masked(f"({kind} without an id)")
    return shown_masked(name if isinstance(name, str) else str(name))


def _first_hit(read: str, reading: Reading) -> Finding | None:
    """The first strong credential in *read*, else the first weak one, read
    as *reading* says; ``None`` for none."""
    hits = find_url_credentials(
        read, scp=reading.scp, account=reading.account, embedded=reading.embedded
    )
    return next((hit for hit in hits if not hit.weak), hits[0] if hits else None)


def _read_hit(value: str, reading: Reading) -> tuple[str, Finding] | None:
    """*value* as read and the first strong credential in it, else the first
    weak one; ``None`` for none. Read as written, then with every
    display escape written back, whichever field holds it
    (:func:`~pitloom.core.untrusted_text.unescape_display_controls_any`):
    the display escape of a build or a merge runs before this check, as
    text, percent-encoded or in JSON by the property, so a format character
    in front of a scheme or inside a parameter name hides nothing."""
    weak = None
    for read in dict.fromkeys((value, unescape_display_controls_any(value))):
        hit = _first_hit(read, reading)
        if hit is not None and not hit.weak:
            return read, hit
        if weak is None and hit is not None:
            weak = (read, hit)
    return weak


def _value_hit(
    value: str, reading: Reading, written: str | None
) -> tuple[str, str, Finding] | None:
    """The text a credential is found in, the text read and the hit:
    :func:`_read_hit` of *value*, read back; when it finds none, the first
    hit in *written*, the same value as written, when given. As written
    only: its display escapes are the read-back value's, whose unescaped
    view :func:`_read_hit` reads."""
    hit = _read_hit(value, reading)
    if hit is not None:
        return value, hit[0], hit[1]
    if written is None:
        return None
    first = _first_hit(written, reading)
    return None if first is None else (written, written, first)


def find_graph_credentials(
    graph: list[dict[str, Any]], *, every_string: bool = False
) -> list[GraphFinding]:
    """Each distinct value of a read field of *graph* that holds a
    credential (a weak one included), at the first place it stands, in
    graph order: a value stated in two fields is one finding. With
    *every_string*, every string is read (:func:`check_graph_credentials`).
    A finding is of the text the credential is in, as read back or as
    written: its fingerprint is what an acceptance names."""
    found: dict[str, GraphFinding] = {}
    for element in graph:
        for pointer, value, reading, written in _values(element, every_string):
            if value in found and not found[value].finding.weak:
                continue
            hit = _value_hit(value, reading, written)
            if hit is None:
                continue
            text, read, first = hit
            if text in found and (first.weak or not found[text].finding.weak):
                continue
            found[text] = GraphFinding(
                element_name(element),
                pointer,
                fingerprint(text),
                first,
                text,
                read if read != text else "",
            )
    return list(found.values())
