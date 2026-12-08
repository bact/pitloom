# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Element-level records: the licence facts of every element of one SBOM.

Read from the SPDX 3 JSON-LD graph alone, with no Pitloom import: the
declared and concluded licences (``hasDeclaredLicense``,
``hasConcludedLicense``), the conflict Annotations of the field
``license`` and the provenance of each licence: the keys of the
``fields`` Annotation on the element itself (``license``,
``license_concluded``), on the relationship, or on the licence element,
which several packages may share (``shared`` says how many).

See also: ``_sweep_worker.py`` (which SBOMs), ``_sweep_diff.py`` (how two
runs of these records are compared).
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any

ROLES = {"hasDeclaredLicense": "declared", "hasConcludedLicense": "concluded"}
#: A provenance value longer than this is written as its digest and
#: length (a licence text quoted in ``normalized-from``).
LONG = 120
Node = Mapping[str, Any]


def short(value: object) -> str:
    """*value* as one line: itself, or ``sha256:<12 hex>/<length>`` when
    it is long or holds a line break."""
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True)
    if len(text) <= LONG and "\n" not in text and "\r" not in text:
        return text
    digest = hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:12]
    return f"sha256:{digest}/{len(text)}"


def _statement(node: Node) -> dict[str, Any]:
    try:
        parsed = json.loads(str(node.get("statement", "")))
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def licence_value(node: Node | None, iri: str) -> str:
    """How a licence element is written in a record: its expression, a
    text element as ``text:<name>``, anything else by its type and name;
    an IRI outside the graph by its last part."""
    if node is None:
        return iri.rsplit("/", 1)[-1].rsplit("#", 1)[-1]
    expression = node.get("simplelicensing_licenseExpression")
    if isinstance(expression, str):
        return expression
    return (
        f"{'text' if 'Text' in str(node.get('type')) else node.get('type')}:"
        + short(node.get("name") or "")
    )


def element_name(node: Node) -> str:
    """The identity of an element across two runs: type, name, version."""
    version = node.get("software_packageVersion") or ""
    return " ".join(str(p) for p in (node.get("type"), node.get("name"), version) if p)


def _unique_names(nodes: Iterable[Node], content: Mapping[str, str]) -> dict[str, str]:
    """``spdxId`` to :func:`element_name`, a repeated name told apart by
    its package URL, then by a counter in the order of *content* (what
    each element states for a licence), so that two trees that mint
    other ids number the same elements alike; elements that also state
    the same fall back on ``spdxId`` order."""
    names = {str(n["spdxId"]): element_name(n) for n in nodes if "spdxId" in n}
    purls = {str(n.get("spdxId")): str(n.get("software_packageUrl", "")) for n in nodes}
    for _ in range(2):
        counts = Counter(names.values())
        seen: Counter[str] = Counter()
        for spdx_id in sorted(names, key=lambda i: (content.get(i, ""), i)):
            name = names[spdx_id]
            if counts[name] < 2:
                continue
            if purls.get(spdx_id) and purls[spdx_id] not in name:
                names[spdx_id] = f"{name} {purls[spdx_id]}"
            else:
                seen[name] += 1
                names[spdx_id] = f"{name} #{seen[name]}"
    return names


def _conflict_line(statement: Mapping[str, Any]) -> str:
    parts = sorted(
        f"{c.get('role')}={short(c.get('value'))} <- {short(c.get('source'))}"
        for c in statement.get("candidates", [])
        if isinstance(c, dict)
    )
    return " || ".join(parts)


def _keys(fields: Mapping[str, Any]) -> dict[str, str]:
    return {k: short(v) for k, v in sorted(fields.items())}


def _licence_keys(statement: dict[str, Any]) -> dict[str, dict[str, str]]:
    """The provenance keys of each licence field of a fields statement: a
    fields/2 statement holds them under "legacy" until the licence area
    writes claims, a fields/1 statement under "fields"."""
    found: dict[str, dict[str, str]] = {}
    for entries in (statement.get("fields"), statement.get("legacy")):
        for name, keys in entries.items() if isinstance(entries, dict) else ():
            if str(name).startswith("license") and isinstance(keys, dict):
                found[str(name)] = _keys(keys)
    return found


def _annotations(
    nodes: Iterable[Node],
) -> tuple[dict[str, list[str]], dict[str, dict[str, dict[str, str]]]]:
    """The licence conflicts by subject, and the provenance keys of each
    licence field (``license``, ``license_concluded``) by subject: an
    element, a relationship or a licence element."""
    conflicts: dict[str, list[str]] = defaultdict(list)
    provenance: dict[str, dict[str, dict[str, str]]] = defaultdict(dict)
    for node in nodes:
        if node.get("type") != "Annotation":
            continue
        statement = _statement(node)
        subject = str(node.get("subject"))
        if statement.get("kind") == "conflict" and statement.get("field") == "license":
            conflicts[subject].append(_conflict_line(statement))
        provenance[subject].update(_licence_keys(statement))
    return conflicts, provenance


def _entry(role: str, value: str, where: str, field: str, keys: dict[str, str]) -> Any:
    return {"role": role, "value": value, "on": where, "field": field, "keys": keys}


def _new_record(target: str, name: str, root: bool) -> dict[str, Any]:
    return {
        "record": "element",
        "id": f"{target} :: {name}",
        "target": target,
        "root": root,
        "declared": [],
        "concluded": [],
        "conflicts": [],
        "provenance": [],
    }


def _licence_entries(
    relation: Node,
    by_id: Mapping[str, Node],
    provenance: Mapping[str, dict[str, dict[str, str]]],
    users: Mapping[str, int],
) -> Iterator[tuple[str, str, list[Any]]]:
    """For each licence of *relation*: its role, how it is written, and
    the provenance on the relationship and on the licence element."""
    role = ROLES[str(relation["relationshipType"])]
    for licence in (str(t) for t in relation.get("to", [])):
        value = licence_value(by_id.get(licence), licence)
        entries = []
        for where, subject in (
            ("rel", str(relation.get("spdxId"))),
            ("licence", licence),
        ):
            for field, keys in provenance.get(subject, {}).items():
                entry = _entry(role, value, where, field, keys)
                entry["shared"] = users[licence] if where == "licence" else 1
                entries.append(entry)
        yield role, value, entries


def _own_entries(fields: Mapping[str, dict[str, str]]) -> list[Any]:
    """The provenance an element's own Annotation gives its licence
    fields: ``license_concluded`` is the concluded one's."""
    entries = []
    for field, keys in fields.items():
        role = "concluded" if field.endswith("concluded") else "declared"
        entries.append({**_entry(role, "", "element", field, keys), "shared": 1})
    return entries


@dataclass(frozen=True)
class _Graph:
    """What :func:`element_records` reads off one SBOM's graph."""

    by_id: dict[str, Node]
    names: dict[str, str]
    roots: set[str]
    relations: list[Node]
    users: Counter[str]
    conflicts: dict[str, list[str]]
    provenance: dict[str, dict[str, dict[str, str]]]


def _graph(document: Mapping[str, Any]) -> _Graph:
    nodes: list[Node] = [n for n in document.get("@graph", []) if isinstance(n, dict)]
    relations = [
        n
        for n in nodes
        if n.get("type") == "Relationship" and n.get("relationshipType") in ROLES
    ]
    roots = {
        str(root)
        for node in nodes
        if node.get("type") == "software_Sbom"
        for root in node.get("rootElement", [])
    }
    conflicts, provenance = _annotations(nodes)
    by_id = {str(n["spdxId"]): n for n in nodes if "spdxId" in n}
    stated: dict[str, list[str]] = defaultdict(list)
    for relation in relations:
        role = ROLES[str(relation["relationshipType"])]
        stated[str(relation.get("from"))].extend(
            f"{role}={licence_value(by_id.get(str(to)), str(to))}"
            for to in relation.get("to", [])
        )
    content = {
        spdx_id: " ".join(sorted(stated[spdx_id]) + sorted(conflicts.get(spdx_id, [])))
        for spdx_id in set(stated) | set(conflicts)
    }
    return _Graph(
        by_id=by_id,
        names=_unique_names(nodes, content),
        roots=roots,
        relations=relations,
        users=Counter(str(t) for r in relations for t in r.get("to", [])),
        conflicts=conflicts,
        provenance=provenance,
    )


def element_records(target: str, document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The element records of the SBOM *document* generated for *target*:
    one for each element with a licence or a licence conflict, and one
    for each root element whatever it has. Sorted by id."""
    graph = _graph(document)
    facts: dict[str, dict[str, Any]] = {}

    def fact(spdx_id: str) -> dict[str, Any]:
        name = graph.names.get(spdx_id, spdx_id)
        return facts.setdefault(
            spdx_id, _new_record(target, name, spdx_id in graph.roots)
        )

    for relation in graph.relations:
        record = fact(str(relation.get("from")))
        for role, value, found in _licence_entries(
            relation, graph.by_id, graph.provenance, graph.users
        ):
            record[role].append(value)
            record["provenance"].extend(found)
    for subject, lines in graph.conflicts.items():
        fact(subject)["conflicts"].extend(lines)
    for spdx_id in sorted(graph.roots | set(facts)):
        record = fact(spdx_id)
        record["provenance"].extend(_own_entries(graph.provenance.get(spdx_id, {})))
        for key in ("declared", "concluded", "conflicts"):
            record[key].sort()
        record["provenance"].sort(key=lambda p: json.dumps(p, sort_keys=True))
    return sorted(facts.values(), key=lambda r: str(r["id"]))
