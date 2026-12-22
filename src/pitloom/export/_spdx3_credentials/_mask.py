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
and its copy in a statement or a provenance comment line Pitloom writes. An
id, a file's path and free text are never changed: a URL in one that holds
such a value is only told of.

See also: :mod:`pitloom.core.unkept_params` (the reading) and
:mod:`pitloom.export._spdx3_credentials._check` (the lines said).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.claim import SOURCE_OUTCOME_KEY
from pitloom.core.internal_error import reraise_internal
from pitloom.core.unkept_params import (
    holds_mask,
    mask_located,
    mask_unkept,
    mask_value,
)
from pitloom.core.untrusted_text import rewritten_json
from pitloom.core.url_masking import URL_AS_PATH_RE
from pitloom.export._spdx3_credentials._fields import (
    CLAIM_COMMENT_PREFIX,
    ENTRY_SEPARATOR,
    FIELD_SEPARATOR,
    JSON_CONTENT_TYPE,
    NOTE_SEPARATOR,
    PITLOOM_SCHEMA_PREFIX,
    PROVENANCE_COMMENT_PREFIX,
    SOURCE_OUTCOME_COMMENT_PREFIX,
    STATEMENT_ID_KEYS,
    VALUE_FIELDS,
    is_path_key,
    is_prose_key,
)

__all__ = ["Stated", "mask_graph_values", "mask_object_values"]


@dataclass
class Stated:
    """What :func:`mask_graph_values` left in a graph, each distinct text
    once, in graph order: the values stated *masked*, and the values and the
    URLs of free text stated *as_written*."""

    masked: dict[str, None] = field(default_factory=dict)
    as_written: dict[str, None] = field(default_factory=dict)

    def value(self, text: str) -> str:
        """The value *text* as the SBOM states it."""
        return self._noted(mask_value(text))

    def located(self, text: str) -> str:
        """The same where a file's path may stand."""
        return self._noted(mask_located(text))

    def _noted(self, text: str) -> str:
        if mask_unkept(text) != text:
            self.as_written[text] = None
        elif holds_mask(text):
            self.masked[text] = None
        return text

    def passed(self, text: str) -> str:
        """*text*, not a value, as it is; each URL of it, to the next white
        space, noted when it holds a value to tell of."""
        for word in text.split() if "://" in text else ():
            start = URL_AS_PATH_RE.search(word)
            url = "" if start is None else word[start.start() :]
            if mask_unkept(url) != url:
                self.as_written[url] = None
        return text


def _segments(text: str, stated: Stated, prose: bool) -> str:
    """*text*, segments ``Key: value`` or notes joined by
    :data:`NOTE_SEPARATOR`, each value as :func:`_leaf` states it."""
    parts = []
    for part in text.split(NOTE_SEPARATOR):
        key, sep, value = part.partition(FIELD_SEPARATOR)
        if not sep:
            key, value = "", part
        parts.append(key + sep + _leaf(value, key, stated, prose))
    return NOTE_SEPARATOR.join(parts)


def _leaf(text: str, key: str, stated: Stated, prose: bool) -> str:
    """The string *text* of *key* in what Pitloom states of a value, as the
    SBOM states it; *prose*: of a field of free text."""
    if key in STATEMENT_ID_KEYS:
        return stated.passed(text)
    if is_path_key(key):
        return stated.located(text)
    return stated.passed(text) if prose else stated.value(text)


def _statement(node: Any, key: str, stated: Stated, prose: bool) -> Any:
    """*node*, at *key* of a statement Pitloom writes, each string of it as
    :func:`_leaf` states it. A string is free text (*prose*) when a key it
    stands under, or the ``field`` stated beside it, names a field of free
    text."""
    if isinstance(node, dict):
        of = node.get("field")
        prose = prose or (isinstance(of, str) and is_prose_key(of))
        # Loops, not comprehensions: one stack frame per nesting level.
        mapping = {}
        for name, item in node.items():
            mapping[name] = _statement(item, name, stated, prose or is_prose_key(name))
        return mapping
    if isinstance(node, list):
        items = []
        for item in node:
            items.append(_statement(item, key, stated, prose))
        return items
    if not isinstance(node, str):
        return node
    if key in ("note", SOURCE_OUTCOME_KEY):
        return _segments(node, stated, prose)
    return _leaf(node, key, stated, prose)


def _own_statement(text: str, stated: Stated) -> str:
    """The JSON statement *text*, masked when Pitloom writes its schema."""

    def masked(data: Any) -> Any:
        schema = data.get("schema") if isinstance(data, dict) else None
        if isinstance(schema, str) and schema.startswith(PITLOOM_SCHEMA_PREFIX):
            return _statement(data, "", stated, False)
        stated.passed(text)
        return data

    try:
        return rewritten_json(text, masked)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return stated.passed(text)


def _comment(text: str, stated: Stated) -> str:
    """The comment *text*, each provenance line Pitloom writes masked."""
    lines = text.split("\n")
    for at, line in enumerate(lines):
        if line.startswith(SOURCE_OUTCOME_COMMENT_PREFIX):
            start = len(SOURCE_OUTCOME_COMMENT_PREFIX)
            lines[at] = line[:start] + _segments(line[start:], stated, False)
            continue
        for prefix in (PROVENANCE_COMMENT_PREFIX, CLAIM_COMMENT_PREFIX):
            if line.startswith(prefix):
                entries = []
                for entry in line[len(prefix) :].split(ENTRY_SEPARATOR):
                    name, sep, source = entry.partition(FIELD_SEPARATOR)
                    source = _segments(source, stated, is_prose_key(name))
                    entries.append(name + sep + source)
                lines[at] = prefix + ENTRY_SEPARATOR.join(entries)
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
    return isinstance(text, str) and text.lstrip().startswith(name.removesuffix("..."))


def _string(text: str, key: str, parent: dict[str, Any], stated: Stated) -> str:
    """The string *text* of *key* in *parent*, an element or an object in
    one, as the SBOM states it."""
    if key == "locationHint":
        return stated.located(text)
    if key in VALUE_FIELDS and not (key == "name" and _is_no_value_name(parent, text)):
        return stated.value(text)
    if key == "comment":
        return _comment(text, stated)
    if key == "statement" and parent.get("contentType") == JSON_CONTENT_TYPE:
        return _own_statement(text, stated)
    return stated.passed(text)


def mask_graph_values(graph: list[dict[str, Any]]) -> Stated:
    """Mask, in place, each ``code`` and ``model_key`` value of the values
    of *graph* (:func:`~pitloom.core.unkept_params.mask_value`: a value that
    holds another credential stays as written), and return what is stated.
    Masking a masked graph changes nothing, and no id is ever changed."""
    stated = Stated()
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
