# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read the content facts of one SBOM, as data (the JSON-LD graph).

A content fact is a digest, a size or a count Pitloom writes. One
:class:`Fact` is kept for each (run, element, field): its value and the
provenance entry recorded for it, in the two forms Pitloom writes (the
fields Annotation's entry and the comment line's text). An entry is read
from either version of the fields statement (a version 1 entry, or a
version 2 claim record or ``legacy`` entry) and from either comment line;
a run record (``kind: run``) is not a fields statement and is ignored.

A source outcome (a string of a version 2 statement's list
``source_outcome``, or a ``source_outcome`` entry of the ``/2`` comment
line) is a record too, of the kind ``outcome``, one per (run, element,
source): its field is ``source_outcome.<source>``, its value the string
from ``Outcome:`` on.

Fields: ``verifiedUsing.<algorithm>`` (a digest), a size property
(``dataset_datasetSize``), ``parameter_count`` and ``properties.<name>``
(a count). A provenance entry whose key is a content fact but whose value
is not in the SBOM (a pointer's digest) is a fact with no value.

See also: ``_cs_constants.py`` (the names), ``_cs_diff.py``.
"""

from __future__ import annotations

import json
from typing import Any, NamedTuple

import _cs_constants as k


class Fact(NamedTuple):
    """One content fact: *run*, *element* (its ``spdxId``), *field* and its
    *kind* (digest, size or count), the *value* (``None``: no value in the
    SBOM) and the provenance entries (``None``: none in that form)."""

    run: str
    element: str
    field: str
    kind: str
    value: str | None
    annotation: str | None
    comment: str | None

    @property
    def key(self) -> tuple[str, str, str]:
        """What identifies the fact between two trees."""
        return (self.run, self.element, self.field)


def _text(value: Any) -> str:
    """*value* as the string a fact carries."""
    if isinstance(value, str):
        return value
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _json_object(text: Any) -> dict[str, Any]:
    """The object in the JSON *text*, or ``{}`` (not a string, not JSON,
    not an object)."""
    if not isinstance(text, str):
        return {}
    try:
        loaded = json.loads(text)
    except ValueError:
        return {}
    return loaded if isinstance(loaded, dict) else {}


def comment_entries(comment: Any) -> dict[str, str]:
    """The provenance entries of an element's comment: key to text, from
    every ``Metadata provenance:`` and ``Metadata provenance/2:`` line (a
    field is on one line only; none: ``{}``)."""
    if not isinstance(comment, str):
        return {}
    entries: dict[str, str] = {}
    for line in comment.splitlines():
        prefix = k.COMMENT_PREFIX.match(line)
        if prefix is None:
            continue
        body = line[prefix.end() :]
        marks = list(k.COMMENT_ENTRY.finditer(body))
        for index, mark in enumerate(marks):
            end = marks[index + 1].start() if index + 1 < len(marks) else len(body)
            entries.setdefault(mark.group(1), body[mark.end() : end])
    return entries


def comment_outcomes(comment: Any) -> list[str]:
    """The text of every ``source_outcome`` entry of an element's comment,
    in order (none: ``[]``)."""
    if not isinstance(comment, str):
        return []
    found: list[str] = []
    for line in comment.splitlines():
        prefix = k.COMMENT_PREFIX.match(line)
        if prefix is None:
            continue
        body = line[prefix.end() :]
        marks = list(k.COMMENT_ENTRY.finditer(body))
        ends = [mark.start() for mark in marks[1:]] + [len(body)]
        for mark, end in zip(marks, ends, strict=False):  # no mark: no end used
            if mark.group(1) == k.OUTCOME_KEY:
                found.append(body[mark.end() : end])
    return found


def _outcome_parts(text: str) -> tuple[str, str]:
    """The source of an outcome string *text* and the string from its
    ``Outcome:`` segment on (the whole *text* when it has none)."""
    source, _, _ = text.partition(" | ")
    source = source.removeprefix("Source: ")
    _, mark, rest = text.partition(k.OUTCOME_MARK)
    if not mark:
        return source, text
    return source, mark + rest


def _outcome_facts(
    run: str, spdx_id: str, annotated: list[Any], commented: list[str]
) -> list[Fact]:
    """One fact per source named by an outcome of either form."""
    found: dict[str, list[str | None]] = {}
    for form, texts in ((0, annotated), (1, commented)):
        for text in texts:
            if isinstance(text, str):
                source, value = _outcome_parts(text)
                slot = found.setdefault(source, [value, None, None])
                if slot[form + 1] is None:  # the first of its form
                    slot[form + 1] = text
    return [
        Fact(run, spdx_id, f"{k.OUTCOME_KEY}.{source}", k.OUTCOME, *found[source])
        for source in sorted(found)
    ]


def _digest_values(element: dict[str, Any]) -> dict[str, str]:
    """``verifiedUsing.<algorithm>`` to value for an element; several
    digests of one algorithm are joined, sorted, by a comma."""
    found: dict[str, list[str]] = {}
    digests = element.get(k.DIGEST_PROPERTY)
    for digest in digests if isinstance(digests, list) else []:
        if isinstance(digest, dict) and k.DIGEST_ALGORITHM in digest:
            name = f"{k.DIGEST_PROPERTY}.{_text(digest[k.DIGEST_ALGORITHM])}"
            found.setdefault(name, []).append(_text(digest.get(k.DIGEST_VALUE)))
    return {name: ",".join(sorted(values)) for name, values in found.items()}


def _parameter_value(element: dict[str, Any]) -> dict[str, str]:
    entries = element.get(k.HYPERPARAMETER_PROPERTY)
    for entry in entries if isinstance(entries, list) else []:
        if isinstance(entry, dict) and entry.get("key") == k.PARAMETER_ENTRY:
            return {k.PARAMETER_FIELD: _text(entry.get("value"))}
    return {}


def element_values(
    element: dict[str, Any], metadata: dict[str, Any]
) -> dict[str, tuple[str, str]]:
    """Field to ``(kind, value)`` for one element: its digests, sizes and
    parameter count, and the counts in its artifact-metadata *metadata*."""
    values = {name: (k.DIGEST, v) for name, v in _digest_values(element).items()}
    for prop in k.SIZE_PROPERTIES:
        if prop in element:
            values[prop] = (k.SIZE, _text(element[prop]))
    values.update({n: (k.COUNT, v) for n, v in _parameter_value(element).items()})
    for key, value in metadata.items():
        field = k.PROPERTIES_PREFIX + key
        if k.is_count_field(field):
            values[field] = (k.COUNT, _text(value))
    return values


def _targets(key: str, values: dict[str, tuple[str, str]]) -> list[tuple[str, str]]:
    """The ``(field, kind)`` pairs a provenance entry named *key* is about
    (none: it is not a content fact)."""
    if key == k.PROV_DIGEST_KEY:
        names = [n for n, (kind, _) in values.items() if kind == k.DIGEST]
        return [(n, k.DIGEST) for n in names] or [(k.DIGEST_PROPERTY, k.DIGEST)]
    if key in k.PROV_OWN_DIGEST_KEYS:
        return [(key, k.DIGEST)]
    if key == k.PROV_SIZE_KEY:
        names = [n for n, (kind, _) in values.items() if kind == k.SIZE]
        return [(n, k.SIZE) for n in names] or [(key, k.SIZE)]
    if k.is_count_field(key):
        return [(key, k.COUNT)]
    return []


def _by_subject(graph: list[Any]) -> dict[str, dict[str, Any]]:
    """Per element id: the merged entries of its fields Annotations
    (``entries``) and the metadata of its artifact-metadata Annotation."""
    found: dict[str, dict[str, Any]] = {}
    for item in graph:
        if not isinstance(item, dict) or item.get("type") != "Annotation":
            continue
        statement = _json_object(item.get("statement"))
        slot = found.setdefault(
            str(item.get("subject")), {"entries": {}, "meta": {}, "outcomes": []}
        )
        kind = statement.get(k.STATEMENT_KIND)
        if kind == k.FIELDS_KIND:
            # Version 1: ``fields`` holds the parsed entries. Version 2:
            # ``field`` holds claim records, ``legacy`` the entries, and
            # ``source_outcome`` the outcome strings.
            for name in (k.FIELDS_MAP, k.CLAIMS_MAP, k.LEGACY_MAP):
                if isinstance(statement.get(name), dict):
                    slot["entries"].update(statement[name])
            if isinstance(statement.get(k.OUTCOME_KEY), list):
                slot["outcomes"].extend(statement[k.OUTCOME_KEY])
        elif kind == k.METADATA_KIND and isinstance(
            statement.get(k.METADATA_MAP), dict
        ):
            slot["meta"].update(statement[k.METADATA_MAP])
    return found


def _facts_of_element(
    run: str, element: dict[str, Any], slot: dict[str, Any]
) -> list[Fact]:
    values = element_values(element, slot["meta"])
    comment = comment_entries(element.get("comment"))
    annotated: dict[str, tuple[str, str | None, str | None, str | None]] = {
        name: (kind, value, None, None) for name, (kind, value) in values.items()
    }
    for key in sorted(set(slot["entries"]) | set(comment)):
        entry = slot["entries"].get(key)
        text = None if entry is None else _text(entry)
        for field, kind in _targets(key, values):
            found = annotated.get(field)
            value = None if found is None else found[1]
            annotated[field] = (kind, value, text, comment.get(key))
    spdx_id = str(element["spdxId"])
    facts = [
        Fact(run, spdx_id, field, kind, value, ann, com)
        for field, (kind, value, ann, com) in sorted(annotated.items())
    ]
    outcomes = comment_outcomes(element.get("comment"))
    return facts + _outcome_facts(run, spdx_id, slot["outcomes"], outcomes)


def usable_sbom(raw: bytes | None) -> dict[str, Any] | None:
    """The SBOM in *raw* when it is usable: JSON, an object, with a
    ``@graph`` list of at least one element; else ``None``. The one
    definition every check of the sweep uses."""
    if raw is None:
        return None
    try:
        loaded = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    graph = loaded.get("@graph") if isinstance(loaded, dict) else None
    if not isinstance(graph, list) or not graph:
        return None
    return dict(loaded)


def creation_times(sbom: Any) -> list[str]:
    """The ``created`` time of every ``CreationInfo`` of the loaded SBOM
    *sbom* (none when it is not a graph)."""
    graph = sbom.get("@graph") if isinstance(sbom, dict) else None
    items = graph if isinstance(graph, list) else []
    return [
        str(item.get("created"))
        for item in items
        if isinstance(item, dict) and item.get("type") == "CreationInfo"
    ]


def facts_of(run: str, sbom: Any) -> list[Fact]:
    """Every content fact of the SBOM *sbom* (a loaded JSON-LD document),
    for run *run*, sorted by element and field. Anything that is not a
    JSON-LD graph of objects has no facts."""
    graph = sbom.get("@graph") if isinstance(sbom, dict) else None
    if not isinstance(graph, list):
        return []
    subjects = _by_subject(graph)
    empty: dict[str, Any] = {"entries": {}, "meta": {}, "outcomes": []}
    facts: list[Fact] = []
    for element in graph:
        if not isinstance(element, dict) or element.get("type") == "Annotation":
            continue
        if isinstance(element.get("spdxId"), str):
            slot = subjects.get(element["spdxId"], empty)
            facts.extend(_facts_of_element(run, element, slot))
    return sorted(facts, key=lambda fact: fact.key)
