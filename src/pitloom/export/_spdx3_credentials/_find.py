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

from dataclasses import dataclass, field
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Final

from pitloom.core.claim import (
    SOURCE_OUTCOME_KEY,
    claim_record,
    parse_claim_string,
)
from pitloom.core.claim.class_problems import is_class_segment
from pitloom.core.credential_policy import fingerprint
from pitloom.core.provenance import (
    unescape_provenance_comment_part,
    unescape_provenance_value,
)
from pitloom.core.unkept_params import shown_masked
from pitloom.export._spdx3_credentials._earlier import (
    PROVENANCE_COMMENT_PREFIX,
    parse_provenance_value,
    provenance_notes,
)
from pitloom.export._spdx3_credentials._fields import (
    CLAIM_COMMENT_PREFIX,
    ENTRY_SEPARATOR,
    FIELD_SEPARATOR,
    FREE_TEXT_RECORD_FIELDS,
    JSON_CONTENT_TYPE,
    NAME_READING,
    NOTE_READING,
    PROSE_FIELDS,
    PROSE_READING,
    SOURCE_OUTCOME_COMMENT_PREFIX,
    TEXT_READING,
    URL_FIELDS,
    URL_READING,
    VALUE_FIELDS,
    VERSION_READING,
    Reading,
    claim_text_reading,
    is_text_name,
)
from pitloom.export._spdx3_credentials._hit import hit_alone, read_hit
from pitloom.export._spdx3_credentials._statements import (
    At,
    Value,
    json_nodes,
    keyed,
    outcome_values,
    pointer_text,
    statement_values,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from pitloom.core.url_masking import Finding

    #: :func:`read_hit`, or it with a memory.
    _ReadHit = Callable[[str, Reading], tuple[str, Finding] | None]

#: How many values :func:`find_graph_credentials` remembers, the last read.
_REMEMBERED_VALUES: Final = 256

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
    #: so the masker sees what the detector saw. *value* when the same. Of
    #: a statement's text, the credential alone
    #: (:func:`~pitloom.export._spdx3_credentials._hit.hit_alone`).
    read: str = field(default="", repr=False)

    @property
    def shown(self) -> str:
        """What a line names the value by, before masking."""
        return self.read or self.value


#: A value of a comment entry: its key, the value read back and the same
#: value as written (``None`` when the two are alike).
_Read = tuple[str, str, "str | None"]


def _entry_values(source: str, claims: bool) -> list[_Read]:
    """The ``(key, value, as written)`` of one comment entry's *source*
    (its escapes undone), by key: a claim string's as the annotation's record
    holds them (:func:`pitloom.core.claim.claim_record`, a list one value
    per item, an object of ``agrees`` and that of a numbered key one per
    value it holds), else
    :func:`_earlier_values`. A claim string's backslash every version
    escapes, so it is read back only."""
    text = unescape_provenance_comment_part(source)
    if claims:
        record = claim_record(parse_claim_string(text, field="").claim)
        found: list[_Read] = []
        classes = _written_classes(text)
        for key in sorted({*record, "reason_class"} if classes else record):
            if key == "reason_class":  # as written: the record derives it
                found += classes
                continue
            value = record[key]
            items = value if isinstance(value, list) else [value]
            for item in items:
                if isinstance(item, str):
                    found.append((key, item, None))
                    continue
                found += [(key, part, None) for part in item.values()]
        return found
    return _earlier_values(text)


def _written_classes(text: str) -> list[_Read]:
    """The value of each ``Reason-Class`` segment of the claim string
    *text*, however badly it is written."""
    found: list[_Read] = []
    for part in text.split(" | "):
        if not is_class_segment(part):
            continue
        written = part.partition("Reason-Class")[2].removeprefix(":").strip()
        value = unescape_provenance_value(written)
        found.append(("reason_class", value, None if value == written else written))
    return found


def _earlier_values(text: str) -> list[_Read]:
    """:func:`_entry_values` of an entry *text* of an earlier release: each
    value, a note each, read back and as written, the two from one segment of
    the string (split first, each read after:
    :func:`~pitloom.export._spdx3_credentials._earlier.provenance_notes`).
    That release escaped no backslash, so its value that holds the six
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


def _comment_values(comment: str, root: At) -> Iterator[Value]:
    """Each value of *comment*, at *root*: of each line that is
    Pitloom's provenance comment, today's or an earlier release's
    (:data:`PROVENANCE_COMMENT_PREFIX`, :data:`CLAIM_COMMENT_PREFIX`), each
    entry's segments, read from its source as the annotation's entry is
    (:func:`_entry_values`: the same values, so the same fingerprints; the
    notes of an earlier release split), the pointer ``/<field>/<key>`` below the
    comment's; of each source outcome's line
    (:data:`SOURCE_OUTCOME_COMMENT_PREFIX`), its values as its statement's
    string is read (:func:`outcome_values`), the pointer
    ``/source_outcome/<n>/<key>``, *n* its place among the comment's
    outcome lines from 0, as in the statement's list
    (``/source_outcome/<n>`` for a segment with no key). The other lines are
    read as one text, at the comment. A value cannot
    forge an entry or a segment: the builders write its ``|`` as
    ``\\u007c`` and a backslash as two
    (:func:`~pitloom.core.provenance.sanitize_provenance_text`), the
    comment writer its ``;``, CR and LF escaped. The comment's reader
    passes an escaped backslash over before it undoes ``\\u003b``, so a
    source holding the literal text of that escape reads back as those six
    characters, the annotation's value (one fingerprint). Each value of
    an earlier release comes with its text as written (:func:`_entry_values`),
    read too."""
    outcomes = 0
    rest: list[str] = []
    for line in comment.split("\n"):
        if line.startswith(SOURCE_OUTCOME_COMMENT_PREFIX):
            text = line[len(SOURCE_OUTCOME_COMMENT_PREFIX) :]
            at = At(At(root, SOURCE_OUTCOME_KEY), str(outcomes))
            outcomes += 1
            for path, value in keyed(at, outcome_values(text)):
                yield path, value, NOTE_READING, ()
            continue
        claims = line.startswith(CLAIM_COMMENT_PREFIX)
        prefix = CLAIM_COMMENT_PREFIX if claims else PROVENANCE_COMMENT_PREFIX
        if not line.startswith(prefix):
            rest.append(line)
            continue
        for entry in line[len(prefix) :].split(ENTRY_SEPARATOR):
            yield from _entry_paths(entry, claims, root)
    if rest:
        yield root, "\n".join(rest), TEXT_READING, ()


def _entry_paths(entry: str, claims: bool, root: At) -> Iterator[Value]:
    """Each value of one comment *entry*, below *root*, of a line of claim
    strings (*claims*) or of an earlier release; of a field whose value is prose, as
    prose."""
    name, sep, source = entry.partition(FIELD_SEPARATOR)
    if not sep:
        yield root, entry, TEXT_READING, ()
        return
    field_name = unescape_provenance_comment_part(name, field=True)
    prose = field_name in FREE_TEXT_RECORD_FIELDS
    at = At(root, field_name)
    for key, value, written in _entry_values(source, claims):
        yield (
            At(at, key) if key else at,
            value,
            claim_text_reading(field_name, value) if prose else NOTE_READING,
            () if written is None else (written,),
        )


def _values(element: dict[str, Any], every_string: bool) -> Iterator[Value]:
    """Each value of *element* read (its other form is the value as written:
    :func:`_entry_values`), in key order (as the output writes it): each
    string but those of :data:`PROSE_FIELDS`; with *every_string*, these too,
    and each as a URL field (:func:`check_graph_credentials`). Iterative: a
    merged document's nesting cannot exhaust the stack."""
    stack: list[tuple[At | None, str, Any, dict[str, Any]]] = [(None, "", element, {})]
    while stack:
        at, key, node, parent = stack.pop()
        if isinstance(node, dict):
            stack.extend(
                (At(at, k), k, node[k], node) for k in sorted(node, reverse=True)
            )
        elif isinstance(node, list):
            stack.extend(
                (At(at, str(index)), key, node[index], parent)
                for index in range(len(node) - 1, -1, -1)
            )
        elif isinstance(node, str) and at is not None:
            yield from _string_values(at, key, node, parent, every_string)


def _string_values(
    at: At, key: str, node: str, parent: dict[str, Any], every_string: bool
) -> Iterator[Value]:
    """The values :func:`_values` reads in the string *node* of *key* at
    *at*, *parent* the object holding it. With *every_string*, a
    statement Pitloom writes is not read as one value too: its line would
    show what the masker reads in no URL."""
    if key in URL_FIELDS:
        yield at, node, URL_FIELDS[key], ()
        return
    prose = key in PROSE_FIELDS or is_text_name(parent, key)
    if key == "simplelicensing_licenseText" and "\n" not in node.strip():
        # A declared licence (its name may be cut), not the text of one.
        yield at, node, claim_text_reading("license", node), ()
    elif every_string and prose:
        yield at, node, PROSE_READING, ()
    if prose:
        return
    own = False
    if key == "statement" and parent.get("contentType") == JSON_CONTENT_TYPE:
        for found in statement_values(node, at, every_string=every_string):
            yield found
            own = True
    elif key == "comment":
        yield from _comment_values(node, at)
    if every_string and not own:
        yield at, node, URL_READING, ()
    elif key in VALUE_FIELDS:
        reading = NAME_READING if key == "name" else VERSION_READING
        yield at, node, reading, ()
    elif key != "comment" and not own:
        yield at, node, TEXT_READING, ()


def graph_strings(graph: list[dict[str, Any]]) -> Iterator[str]:
    """Every string of *graph*, in graph order: each string value of each
    element as written (a description, a name and other prose included),
    then each value read back in a statement Pitloom writes or in its
    provenance comment (:func:`_values`)."""
    for element in graph:
        nodes = json_nodes(element, At(None, ""))
        yield from (node for _, node in nodes if isinstance(node, str))
        for _, value, _, _ in _values(element, False):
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


def _value_hit(
    value: str, reading: Reading, others: tuple[str, ...], reader: _ReadHit
) -> tuple[str, str, Finding] | None:
    """The text a credential is found in, the text read and the hit:
    *reader* (:func:`read_hit`) of *value*, and when it finds none, of each of
    its *others* (:data:`~pitloom.export._spdx3_credentials._statements.Value`)."""
    for text in dict.fromkeys((value, *others)):
        hit = reader(text, reading)
        if hit is not None:
            read, first = hit
            if reading.hit_only:
                read = hit_alone(read, first.weak, reading)
            return text, read, first
    return None


def find_graph_credentials(
    graph: list[dict[str, Any]], *, every_string: bool = False
) -> list[GraphFinding]:
    """Each distinct string of *graph* (but prose:
    :data:`~pitloom.export._spdx3_credentials._fields.PROSE_FIELDS`) that holds a
    credential (a weak one included), at the first place it stands, in
    graph order: a value stated in two fields is one finding. With
    *every_string*, prose is read too (:func:`check_graph_credentials`).
    A finding is of the text the credential is in, as read back or as
    written: its fingerprint is what an acceptance names."""
    found: dict[str, GraphFinding] = {}
    shown: dict[str, str] = {}  # each key a pointer names, masked once
    # The words of a claim stand in thousands of entries. Of this call alone:
    # a value may hold a credential.
    read_once = lru_cache(maxsize=_REMEMBERED_VALUES)(read_hit)
    for element in graph:
        for at, value, reading, others in _values(element, every_string):
            if value in found and not found[value].finding.weak:
                continue
            hit = _value_hit(value, reading, others, read_once)
            if hit is None:
                continue
            text, read, first = hit
            if text in found and (first.weak or not found[text].finding.weak):
                continue
            found[text] = GraphFinding(
                element_name(element),
                pointer_text(at.keys(), shown),
                fingerprint(text),
                first,
                text,
                read if read != text else "",
            )
    return list(found.values())
