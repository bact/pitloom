# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one step that masks the value of a ``code`` or ``model_key``
parameter in an SBOM: :func:`mask_graph_values`, run by the exporter on the
whole graph before it is checked and written; and the same of a merge's
elements before they are compared (:func:`mask_object_values`).

Only a value is masked (owner ruling, 2026-12-22): a URL, a name or a
version (:data:`~pitloom.export._spdx3_credentials._fields.VALUE_FIELDS`),
and its copy in a statement or a provenance comment line Pitloom writes: a
string that is one URL, or whose key names a name, a version or a link
(:func:`~pitloom.export._spdx3_credentials._fields.is_value_key`). An id, a
file's path and free text are never changed: a URL in one that holds such a
value is only told of.

A conflict record's strings are masked of every credential, and every copy of
one of them in the graph, an id and a statement of an earlier release apart
(:mod:`~pitloom.export._spdx3_credentials._conflicts`).

See also: :mod:`pitloom.core.unkept_params` (the reading) and
:mod:`pitloom.export._spdx3_credentials._check` (the lines said).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any, Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.canonical_json import canonical_json, canonical_value
from pitloom.core.claim import SOURCE_OUTCOME_KEY
from pitloom.core.claim.entry import joined_records
from pitloom.core.internal_error import reraise_internal
from pitloom.core.model_keys import DATASET_KEY, ENRICHED_DATASET_PREFIX
from pitloom.core.provenance import (
    escape_provenance_comment_part,
    unescape_provenance_comment_part,
)
from pitloom.core.unkept_params import (
    holds_mask,
    mask_located,
    mask_unkept,
    mask_value,
)
from pitloom.core.untrusted_text import unescape_display_controls
from pitloom.core.url_masking import URL_AS_PATH_RE
from pitloom.export._spdx3_credentials._conflicts import (
    Records,
    mask_conflict_records,
)
from pitloom.export._spdx3_credentials._fields import (
    CLAIM_COMMENT_PREFIX,
    EARLIER_SCHEMA_PREFIX,
    ENTRY_SEPARATOR,
    FIELD_SEPARATOR,
    FREE_TEXT_FIELDS,
    IDENTIFIER_READING,
    JSON_CONTENT_TYPE,
    NOTE_SEPARATOR,
    OF_FIELD_KEYS,
    PITLOOM_SCHEMA_PREFIX,
    PROVENANCE_COMMENT_PREFIX,
    SOURCE_OUTCOME_COMMENT_PREFIX,
    STATEMENT_ID_KEYS,
    URL_FIELDS,
    VALUE_FIELDS,
    is_value_key,
)
from pitloom.export._spdx3_credentials._statements import read_statement

__all__ = ["Stated", "mask_graph_values", "mask_object_values"]

#: Each field that holds an id, never changed.
_ID_FIELDS: Final = frozenset(
    key for key, reading in URL_FIELDS.items() if reading is IDENTIFIER_READING
)
#: A URL in free text: to white space, or a character that ends one where it
#: is quoted or stands in markup or JSON.
_URL_RE: Final = re.compile(rf"{URL_AS_PATH_RE.pattern}[^\s\"'<>\\`]*")
#: The ``schema`` member of an earlier release's statement.
_EARLIER_RE: Final = re.compile(rf'"schema"\s*:\s*"{re.escape(EARLIER_SCHEMA_PREFIX)}')
#: A text that is one URL.
_ONE_URL_RE: Final = re.compile(rf"{URL_AS_PATH_RE.pattern}\S*")


@dataclass
class Stated:
    """What :func:`mask_graph_values` left in a graph, each distinct text
    once, in graph order: the values stated *masked*, and the values and the
    URLs of free text stated *as_written*; *records*, what the conflict
    records held; *kept*, the strings of an earlier release's statements
    that still hold one of those credentials."""

    masked: dict[str, None] = field(default_factory=dict)
    as_written: dict[str, None] = field(default_factory=dict)
    records: Records = field(default_factory=Records, compare=False)
    kept: dict[str, None] = field(default_factory=dict)

    def value(self, text: str) -> str:
        """The value *text* as the SBOM states it."""
        return self._noted(mask_value(text))

    def located(self, text: str) -> str:
        """The same where a file's path may stand."""
        return self._noted(mask_located(text))

    def _noted(self, text: str) -> str:
        """*text*, noted when it holds such a value, or its mask."""
        if mask_unkept(text) != text:
            self.as_written[text] = None
        elif holds_mask(text):
            self.masked[text] = None
        return text

    def passed(self, text: str) -> str:
        """*text*, not a value, as it is; each URL of it noted when it holds
        a value to tell of."""
        for found in _URL_RE.finditer(text) if "://" in text else ():
            if mask_unkept(found[0]) != found[0]:
                self.as_written[found[0]] = None
        return text


class _Kept(Stated):
    """What is stated of a statement not rewritten: each value masking would
    change is left, and noted as written."""

    def value(self, text: str) -> str:
        if mask_value(text) == text:
            return super().value(text)
        self.as_written[text] = None
        return text


def _leaf(text: str, key: str, of: str, stated: Stated) -> str:
    """The string *text* of *key* in a record Pitloom writes of the field
    *of*, as the SBOM states it."""
    if key in STATEMENT_ID_KEYS:
        return stated.passed(text)
    text = stated.records.copied(text)
    named = of if key.lower() in OF_FIELD_KEYS else key
    if is_value_key(named) or _ONE_URL_RE.fullmatch(text):
        return stated.value(text)
    return stated.passed(text)


def _segments(text: str, of: str, stated: Stated) -> str:
    """*text*, segments ``Key: value`` or notes joined by
    :data:`NOTE_SEPARATOR`, each value as :func:`_leaf` states it."""
    parts = []
    for part in text.split(NOTE_SEPARATOR):
        key, sep, value = part.partition(FIELD_SEPARATOR)
        if not sep:
            key, value = "", part
        parts.append(key + sep + _leaf(value, key, of, stated))
    return NOTE_SEPARATOR.join(parts)


def _record(
    node: dict[str, Any], key: str, of: str | None, stated: Stated
) -> dict[str, Any]:
    """The object *node* of a statement, as :func:`_statement` states it."""
    field_of = node.get("field")
    head = colon = rest = ""
    # Of a record, a name; of a ``fields/2`` statement, the map of its records.
    if isinstance(field_of, str):
        # ``enrichment/1`` names a dataset in its field: ``datasets:<name>``.
        head, colon, rest = field_of.partition(":")
        of = head
    # A loop, not a comprehension: fewer stack frames per nesting level.
    items: list[tuple[str, Any]] = []
    for name, item in node.items():
        if name == "field" and colon:
            items.append((name, head + colon + _leaf(rest, head, head, stated)))
        elif key == "field" and name.startswith(ENRICHED_DATASET_PREFIX):
            # ``enrichment/2`` names a dataset in a key: ``dataset.<name>``.
            rest = name.removeprefix(ENRICHED_DATASET_PREFIX)
            shown = _leaf(rest, DATASET_KEY, DATASET_KEY, stated)
            entry = _statement(item, DATASET_KEY, of, stated)
            # Two names that differ in a masked value only are both kept.
            items.append((ENRICHED_DATASET_PREFIX + shown, entry))
        else:
            held = name in OF_FIELD_KEYS or name == "note"
            under = (key if of is None else of) if held else of
            shown = stated.records.copied(name)
            items.append((shown, _statement(item, name, under, stated)))
    return joined_records(items)


def _statement(node: Any, key: str, of: str | None, stated: Stated) -> Any:
    """*node*, at *key* of a statement Pitloom writes, each string of it as
    :func:`_leaf` states it; *of*: the ``field`` a record around it names,
    ``None`` when none does."""
    if isinstance(node, dict):
        return _record(node, key, of, stated)
    if isinstance(node, list):
        items = []
        for item in node:
            items.append(_statement(item, key, of, stated))
        return items
    if not isinstance(node, str):
        return node
    if key in ("note", SOURCE_OUTCOME_KEY):
        return _segments(node, of or "", stated)
    return _leaf(node, key, of or "", stated)


def _strings_of(node: Any) -> Iterator[tuple[str, str]]:
    """Each ``(key, string)`` of *node*, a decoded statement, a key as its
    own string too; *key*: the nearest one above, ``""`` for none. Iterative:
    no nesting exhausts the stack."""
    stack: list[tuple[str, Any]] = [("", node)]
    while stack:
        key, item = stack.pop()
        if isinstance(item, dict):
            for name in sorted(item, reverse=True):
                stack.append((name, item[name]))
                yield name, name
        elif isinstance(item, list):
            stack += [(key, one) for one in reversed(item)]
        elif isinstance(item, str):
            yield key, item


def _note_copies(texts: Iterable[str], stated: Stated) -> None:
    """Note each of *texts*, left as written, that holds a credential of a
    conflict record."""
    for text in texts if stated.records.masks else ():
        if stated.records.pieces.freed(stated.records.copied(text)) != text:
            stated.kept[text] = None


def _keep(data: dict[str, Any], hidden: list[object], stated: Stated) -> None:
    """Note what an earlier release's statement *data*, left as written,
    holds; *hidden*, the values its repeated keys hide."""
    kept = _Kept(stated.masked, stated.as_written)
    try:
        _statement(data, "", None, kept)
    except RecursionError as exc:  # too deep to read by its records
        reraise_internal(exc)
        for key, text in _strings_of(data):
            _leaf(text, key, "", kept)
    for _, text in _strings_of(hidden):
        kept.value(text)
    _note_copies((text for _, text in _strings_of([data, hidden])), stated)


def _parses(text: str) -> bool:
    """Whether *text* is JSON that can be read."""
    try:
        json.loads(text)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return False
    return True


def _is_kept(text: str, stated: Stated) -> bool:
    """Whether the statement *text* is one of an earlier release's schema, in
    any JSON form, noting what it holds: it is never rewritten. One that
    cannot be read is told by its text."""
    own = read_statement(text)
    if own is None:
        if not _EARLIER_RE.search(text) or _parses(text):
            return False
        _note_copies([text], stated)
        return True
    data, hidden = own
    if not data["schema"].startswith(EARLIER_SCHEMA_PREFIX):
        return False
    _keep(data, hidden, stated)
    return True


def _own_statement(text: str, stated: Stated) -> str:
    """The JSON statement *text*, masked when Pitloom writes its schema and
    its form (:func:`~pitloom.core.canonical_json.canonical_value`); one of
    an earlier release's schema is left as stated, its values noted; any
    other came from elsewhere, and is passed on."""
    plain = "=" not in text and "%" not in text and "\\u" not in text
    if plain and not stated.records.masks:
        return text  # no parameter, no value of a conflict record to copy
    if _is_kept(text, stated):
        return text
    try:
        data = canonical_value(text)
        schema = data.get("schema") if isinstance(data, dict) else None
        if isinstance(schema, str) and schema.startswith(PITLOOM_SCHEMA_PREFIX):
            return canonical_json(_statement(data, "", None, stated))
    except RecursionError as exc:
        reraise_internal(exc)
    return stated.passed(_foreign_statement(text, stated))


def _copied_node(node: Any, stated: Stated) -> Any:
    """*node* of a JSON statement, each string and key of it with the
    credentials of the conflict records masked."""
    if isinstance(node, dict):
        found: dict[str, Any] = {}
        for key, item in node.items():
            shown = stated.records.copied(key)
            while shown in found:  # two keys alike once masked: both kept
                shown += " "
            found[shown] = _copied_node(item, stated)
        return found
    if isinstance(node, list):
        return [_copied_node(item, stated) for item in node]
    return stated.records.copied(node) if isinstance(node, str) else node


def _foreign_statement(text: str, stated: Stated) -> str:
    """The statement *text*, not one :func:`_own_statement` rewrites, with
    the credentials of the conflict records masked: JSON by its strings, and
    written again only when one changed."""
    if not stated.records.masks:
        return text
    try:
        data = json.loads(text)
        if not isinstance(data, (dict, list)):
            return stated.records.copied(text)
        masked = _copied_node(data, stated)
        if masked == data:
            return text
        # A number JSON cannot spell (1e400) keeps the text as spelt.
        return json.dumps(masked, separators=(",", ":"), allow_nan=False)
    except ValueError as exc:
        reraise_internal(exc)
    except RecursionError as exc:
        reraise_internal(exc)
    return stated.records.copied(text)


def _entry(entry: str, stated: Stated) -> str:
    """One *entry*, ``field: source``, of a provenance comment line."""
    name, sep, written = entry.partition(FIELD_SEPARATOR)
    source = unescape_provenance_comment_part(written)
    masked = _segments(source, name, stated)
    if masked == source:
        return entry
    return name + sep + escape_provenance_comment_part(masked)


def _comment(text: str, stated: Stated) -> str:
    """The comment *text*, each provenance line Pitloom writes masked."""
    lines = text.split("\n")
    for at, line in enumerate(lines):
        if line.startswith(SOURCE_OUTCOME_COMMENT_PREFIX):
            start = len(SOURCE_OUTCOME_COMMENT_PREFIX)
            lines[at] = line[:start] + _segments(line[start:], "", stated)
            continue
        for prefix in (PROVENANCE_COMMENT_PREFIX, CLAIM_COMMENT_PREFIX):
            if line.startswith(prefix):
                entries = line[len(prefix) :].split(ENTRY_SEPARATOR)
                masked = [_entry(entry, stated) for entry in entries]
                lines[at] = prefix + ENTRY_SEPARATOR.join(masked)
                break
        else:
            stated.passed(line)
    return "\n".join(lines)


def _is_no_value_name(element: dict[str, Any], name: str) -> bool:
    """Whether *name*, of *element*, is a file's path, or a licence's text
    or its first words (cut with ``...``)."""
    kind = str(element.get("type"))
    if kind == "software_File":
        return True
    if not kind.startswith("simplelicensing_"):
        return False
    text = element.get(
        "simplelicensing_licenseText",
        element.get("simplelicensing_licenseExpression"),
    )
    if not isinstance(text, str):
        return False
    start = unescape_display_controls(name.removesuffix("..."))
    return unescape_display_controls(text).strip().startswith(start)


def _is_text_name(parent: dict[str, Any], key: str) -> bool:
    """Whether *key* of *parent* is the name of a licence text: its first
    words."""
    return key == "name" and parent.get("type") == "simplelicensing_SimpleLicensingText"


def _string(text: str, key: str, parent: dict[str, Any], stated: Stated) -> str:
    """The string *text* of *key* in *parent*, an element or an object in
    one, as the SBOM states it."""
    statement = key == "statement" and parent.get("contentType") == JSON_CONTENT_TYPE
    if not (statement or key in _ID_FIELDS):
        text = stated.records.copied(text)
        if key in FREE_TEXT_FIELDS or _is_text_name(parent, key):
            text = stated.records.pieces.freed(text)
        if key == "name":
            text = stated.records.cut(text)
    if key == "locationHint":
        return stated.located(text)
    if key in VALUE_FIELDS and not (key == "name" and _is_no_value_name(parent, text)):
        return stated.value(text)
    if key == "comment":
        return _comment(text, stated)
    if statement:
        return _own_statement(text, stated)
    return stated.passed(text)


def mask_graph_values(graph: list[dict[str, Any]]) -> Stated:
    """Mask, in place, each credential of the conflict records of *graph*
    (:func:`~pitloom.export._spdx3_credentials._conflicts.mask_conflict_records`),
    then each ``code`` and ``model_key`` value of the values
    of *graph* (:func:`~pitloom.core.unkept_params.mask_value`: a value that
    holds another credential stays as written), and return what is stated.
    Masking a masked graph changes nothing, and no id is ever changed."""
    stated = Stated(records=mask_conflict_records(graph))
    stack: list[tuple[Any, Any, str, dict[str, Any]]] = [
        (graph, at, "", {}) for at in reversed(range(len(graph)))
    ]
    # Iterative: a merged document's nesting cannot exhaust the stack.
    while stack:
        holder, at, key, parent = stack.pop()
        node = holder[at]
        if isinstance(node, dict):
            stack += [(node, k, k, node) for k in sorted(node, reverse=True)]
        elif isinstance(node, list):
            stack += [(node, i, key, parent) for i in reversed(range(len(node)))]
        elif isinstance(node, str):
            holder[at] = _string(node, key, parent, stated)
    return stated


def _mask_object(item: spdx3.SHACLObject, stated: Stated) -> None:
    """Mask the values of the one object *item*, in place."""
    names = {
        compact: name for name, _, compact in item.property_keys() if name and compact
    }
    parent = {key: getattr(item, name) for key, name in names.items()}
    parent["type"] = type(item).__name__
    for key, name in names.items():
        value = parent[key]
        if isinstance(value, spdx3.ListProxy):
            for at, one in enumerate(value):
                if isinstance(one, str):
                    value[at] = _string(one, key, parent, stated)
        elif isinstance(value, str) and _string(value, key, parent, stated) != value:
            setattr(item, name, _string(value, key, parent, stated))


def mask_object_values(objects: spdx3.SHACLObjectSet) -> None:
    """:func:`mask_graph_values` of *objects*, an SBOM a merge reads or
    merges into: an SBOM read back states its values masked, so one still in
    memory is compared with it, and named in a line, as it will be written."""
    stated = Stated()
    for item in objects.foreach():
        _mask_object(item, stated)
