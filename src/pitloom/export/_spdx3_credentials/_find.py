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

from dataclasses import dataclass, field, replace
from functools import lru_cache
from itertools import chain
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
from pitloom.core.shown_address import shown_address
from pitloom.core.unkept_params import shown_masked, undo_escapes
from pitloom.core.unshown import UNSHOWN
from pitloom.export._spdx3_credentials._fields import (
    CLAIM_COMMENT_PREFIX,
    ENTRY_SEPARATOR,
    EVERY_READING,
    FIELD_SEPARATOR,
    FREE_TEXT_RECORD_FIELDS,
    JSON_CONTENT_TYPE,
    NAME_READING,
    NOTE_READING,
    PROSE_FIELDS,
    PROSE_READING,
    SOURCE_OUTCOME_COMMENT_PREFIX,
    TEXT_READING,
    TOKEN_READING,
    URL_FIELDS,
    URL_READING,
    VALUE_FIELDS,
    VERSION_READING,
    Reading,
    claim_text_reading,
    is_text_name,
    without_tokens,
)
from pitloom.export._spdx3_credentials._hit import (
    bare_token,
    quoted,
    read_hit,
    shows_token,
)
from pitloom.export._spdx3_credentials._places import At, Pointers, json_nodes
from pitloom.export._spdx3_credentials._statements import (
    Value,
    keyed,
    outcome_values,
    statement_values,
    unread_segments,
)
from pitloom.messages._field_writers import NAME_CHARACTERS, cut_masked

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    #: A :data:`~pitloom.export._spdx3_credentials._statements.Value`, or a
    #: key of the element itself, which stands at no place in it.
    _Placed = tuple[At | None, str, Reading, tuple[str, ...]]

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

    #: The spdxId (or ``@id``) of the element holding it, masked, a long one
    #: cut (:func:`element_name`).
    element: str
    #: Where in that element (RFC 6901); for a statement or provenance
    #: comment, on into the statement's JSON (``/statement/metadata/<key>``)
    #: or the comment's provenance entry (``/comment/<field>/note``): the
    #: last part names no JSON value of the element. The start of a very long
    #: one (:data:`~pitloom.export._spdx3_credentials._places.POINTER_CHARACTERS`).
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
    #: (:func:`~pitloom.export._spdx3_credentials._hit.quoted`).
    read: str = field(default="", repr=False)
    #: Whether the value stands only as the name of a file or directory.
    file_name: bool = False

    @property
    def shown(self) -> str:
        """What a line names the value by, before masking."""
        return self.read or self.value


#: A value of a comment entry: its key, the value read back and the same
#: value as written (``None`` when the two are alike).
_Read = tuple[str, str, "str | None"]


def _entry_values(source: str) -> list[_Read]:
    """The ``(key, value, as written)`` of one comment entry's *source*, a
    claim string (its escapes undone), by key, as the annotation's record
    holds them (:func:`pitloom.core.claim.claim_record`, a list one value
    per item, an object of ``agrees`` and that of a numbered key one per
    value it holds)."""
    text = unescape_provenance_comment_part(source)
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


def _comment_values(comment: str, root: At) -> Iterator[Value]:
    """Each value of *comment*, at *root*: of each line that is
    Pitloom's provenance comment (:data:`CLAIM_COMMENT_PREFIX`), each
    entry's segments, read from its source as the annotation's entry is
    (:func:`_entry_values`: the same values, so the same fingerprints),
    the pointer ``/<field>/<key>`` below the comment's; of each source outcome's line
    (:data:`SOURCE_OUTCOME_COMMENT_PREFIX`), its values as its statement's
    string is read (:func:`outcome_values`), the pointer
    ``/source_outcome/<n>/<key>``, *n* its place among the comment's
    outcome lines from 0, as in the statement's list
    (``/source_outcome/<n>`` for a segment with no key, or what no value
    states: :func:`unread_segments`). The other lines are
    read as one text, at the comment. A value cannot
    forge an entry or a segment: the builders write its ``|`` as
    ``\\u007c`` and a backslash as two
    (:func:`~pitloom.core.provenance.sanitize_provenance_text`), the
    comment writer its ``;``, CR and LF escaped. The comment's reader
    passes an escaped backslash over before it undoes ``\\u003b``, so a
    source holding the literal text of that escape reads back as those six
    characters, the annotation's value (one fingerprint)."""
    outcomes = 0
    rest: list[str] = []
    for line in comment.split("\n"):
        if line.startswith(SOURCE_OUTCOME_COMMENT_PREFIX):
            text = line[len(SOURCE_OUTCOME_COMMENT_PREFIX) :]
            at = At(At(root, SOURCE_OUTCOME_KEY), str(outcomes))
            outcomes += 1
            values = outcome_values(text)
            for path, value in keyed(at, values):
                yield path, value, NOTE_READING, ()
            for value in unread_segments(text, values):
                yield at, value, NOTE_READING, ()
            continue
        if not line.startswith(CLAIM_COMMENT_PREFIX):
            rest.append(line)
            continue
        for entry in line[len(CLAIM_COMMENT_PREFIX) :].split(ENTRY_SEPARATOR):
            yield from _entry_paths(entry, root)
    if rest:
        yield root, "\n".join(rest), TEXT_READING, ()


def _entry_paths(entry: str, root: At) -> Iterator[Value]:
    """Each value of one comment *entry*, below *root*, of a line of claim
    strings, the field's name included; of a field whose value is prose, as
    prose. Last, at the field, what the claim does not state of its source
    (:func:`unread_segments`): a key no claim has, or a second one, with its
    value."""
    name, sep, source = entry.partition(FIELD_SEPARATOR)
    if not sep:
        yield root, entry, TEXT_READING, ()
        return
    field_name = unescape_provenance_comment_part(name, field=True)
    prose = field_name in FREE_TEXT_RECORD_FIELDS
    at = At(root, field_name)
    # A token at the comment: the pointer of the field would show the name.
    yield root, field_name, TOKEN_READING, ()
    yield at, field_name, TEXT_READING, ()

    def reading(value: str) -> Reading:
        return claim_text_reading(field_name, value) if prose else NOTE_READING

    values = _entry_values(source)
    for key, value, written in values:
        others = () if written is None else (written,)
        yield At(at, key) if key else at, value, reading(value), others
    pairs = [(key, value) for key, value, _ in values]
    text = unescape_provenance_comment_part(source)
    for value in unread_segments(text, pairs):
        yield at, value, reading(value), ()


def _values(element: dict[str, Any], every_string: bool) -> Iterator[Value]:
    """Each value of *element* read (its other form is the value as written:
    :func:`_entry_values`), in key order (as the output writes it): each
    string, those of :data:`PROSE_FIELDS` for an access token only; with
    *every_string*, these as one value too, and each as a URL field
    (:func:`check_graph_credentials`). Iterative: a merged document's nesting
    cannot exhaust the stack."""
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


def _comment_reads(comment: str, at: At, every_string: bool) -> Iterator[Value]:
    """:func:`_comment_values`; with *every_string*, which reads *comment*
    whole too, no access token is told in one, so each is told once."""
    for place, text, reading, others in _comment_values(comment, at):
        how = without_tokens(reading) if every_string else reading
        yield place, text, how, others


def _in_its_text(node: str, key: str, parent: dict[str, Any]) -> bool:
    """Whether *node*, of *key* of *parent*, is the name of a licence text
    beside it whose first access token is the name's: told of in the text."""
    text = parent.get("simplelicensing_licenseText")
    if not (is_text_name(parent, key) and isinstance(text, str)):
        return False
    token = bare_token(node)
    return bool(token) and token == bare_token(text)


def _unescaped(key: str, node: str) -> tuple[str, ...]:
    """The other form of the string *node* of *key*: of a statement, JSON of
    another tool, its escapes undone."""
    if key != "statement" or "\\" not in node:
        return ()
    return (undo_escapes(node),)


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
    elif prose and not _in_its_text(node, key, parent):
        yield at, node, TOKEN_READING, ()
    if prose:
        return
    own = False
    if key == "statement" and parent.get("contentType") == JSON_CONTENT_TYPE:
        for found in statement_values(node, at, every_string=every_string):
            yield found
            own = True
    elif key == "comment":
        yield from _comment_reads(node, at, every_string)
    if every_string and not own:
        reading = EVERY_READING.get(key, URL_READING)
        yield at, node, reading, _unescaped(key, node)
    elif key in VALUE_FIELDS:
        reading = NAME_READING if key == "name" else VERSION_READING
        yield at, node, reading, ()
    elif key != "comment" and not own:
        yield at, node, TEXT_READING, _unescaped(key, node)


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
    """*element*'s id, masked and, when long, cut, so a line for each of many
    values does not copy it whole; for one without an id, its type."""
    name = element.get("spdxId") or element.get("@id")
    if not name and "@context" in element:
        return "(the document's top level)"
    if not name:
        kind = element.get("type") or "an element"
        return shown_masked(f"({kind} without an id)")
    text = name if isinstance(name, str) else str(name)
    shown = shown_masked(text)
    # Only where a value is masked may a password stand after the host.
    shown = shown_address(text) if "***" in shown else shown
    return UNSHOWN if shows_token(shown, text) else cut_masked(shown, NAME_CHARACTERS)


def _value_hit(
    value: str, reading: Reading, others: tuple[str, ...], reader: _ReadHit
) -> tuple[str, str, Finding] | None:
    """The text a credential is found in, the text read and the hit:
    *reader* (:func:`read_hit`) of *value*, and when it finds none, or a weak
    one, of each of its *others*
    (:data:`~pitloom.export._spdx3_credentials._statements.Value`): the first
    that is not weak, else the first."""
    weak = None
    for text in dict.fromkeys((value, *others)):
        hit = reader(text, reading)
        if hit is not None:
            read, first = hit
            if reading.hit_only:
                read = quoted(first, reading)
            if not first.weak:
                return text, read, first
            weak = weak or (text, read, first)
    return weak


def _is_file_name(element: dict[str, Any], at: At | None) -> bool:
    """Whether *at* is the name of *element*, a file or directory."""
    named = at is not None and at.parent is None and at.key == "name"
    return named and element.get("type") == "software_File"


class _Findings:
    """The findings of one graph, by the text each is of: the first strong
    one, else the first (:func:`find_graph_credentials`)."""

    def __init__(self) -> None:
        self._found: dict[str, GraphFinding] = {}
        #: The texts that stand in a place other than a file's name.
        self._elsewhere: set[str] = set()
        self._pointers = Pointers()
        #: The keys of the objects read.
        self._keys: set[str] = set()
        # The words of a claim stand in thousands of entries. Of this graph
        # alone: a value may hold a credential.
        self._read = lru_cache(maxsize=_REMEMBERED_VALUES)(read_hit)

    def _strong(self, text: str) -> bool:
        return text in self._found and not self._found[text].finding.weak

    def add(self, element: dict[str, Any], every_string: bool) -> None:
        """Those of each value of *element*."""
        name = ""
        values: Iterator[_Placed] = chain(
            _values(element, every_string), self._new_keys(element)
        )
        for at, value, reading, others in values:
            known = self._strong(value)
            hit = None if known else _value_hit(value, reading, others, self._read)
            if known or hit is not None:
                text = value if hit is None else hit[0]
                if not _is_file_name(element, at):
                    self._elsewhere.add(text)
            if hit is not None and self._is_new(hit[0], hit[2]):
                name = name or element_name(element)
                self._found[hit[0]] = self._finding(name, at, hit)

    def _new_keys(self, element: dict[str, Any]) -> Iterator[_Placed]:
        """Each key in *element* that no element before it has, for an access
        token, at the object: the pointer of the key would show the text
        around it. A handful of keys name thousands of values."""
        stack: list[tuple[At | None, object]] = [(None, element)]
        while stack:
            at, node = stack.pop()
            if isinstance(node, dict):
                new = sorted(node.keys() - self._keys)
                self._keys.update(new)
                yield from ((at, key, TOKEN_READING, ()) for key in new)
                stack.extend((At(at, k), node[k]) for k in sorted(node, reverse=True))
            elif isinstance(node, list):
                last = len(node) - 1
                stack.extend((At(at, str(i)), node[i]) for i in range(last, -1, -1))

    def _is_new(self, text: str, finding: Finding) -> bool:
        """Whether *finding* is the first of *text*, or its first strong one."""
        return text not in self._found or not (finding.weak or self._strong(text))

    def _finding(
        self, name: str, at: At | None, hit: tuple[str, str, Finding]
    ) -> GraphFinding:
        text, read, first = hit
        shown = read if read != text else ""
        pointer = self._pointers.text(at) or "/"  # a key of the element itself
        return GraphFinding(name, pointer, fingerprint(text), first, text, shown)

    def all(self) -> list[GraphFinding]:
        """Each, in the order first found."""
        return [
            item if text in self._elsewhere else replace(item, file_name=True)
            for text, item in self._found.items()
        ]


def find_graph_credentials(
    graph: list[dict[str, Any]], *, every_string: bool = False
) -> list[GraphFinding]:
    """Each distinct string of *graph* that holds a credential (a weak one
    included; of prose,
    :data:`~pitloom.export._spdx3_credentials._fields.PROSE_FIELDS`, an access
    token only), at the first place it stands, in
    graph order: a value stated in two fields is one finding. With
    *every_string*, prose is read for more (:func:`check_graph_credentials`).
    A finding is of the text the credential is in, as read back or as
    written: its fingerprint is what an acceptance names."""
    findings = _Findings()
    for element in graph:
        findings.add(element, every_string)
    return findings.all()
