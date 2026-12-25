# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Element-level records: the licence facts of every element of one SBOM.

Read from the SPDX 3 JSON-LD graph alone, with no Pitloom import: the
declared and concluded licences (``hasDeclaredLicense``,
``hasConcludedLicense``), the conflict Annotations of the field
``license`` and the provenance of each licence: the keys of the
``fields`` Annotation on the element itself (``license``: a package's
claims, declared and concluded; ``license_concluded`` in an older SBOM), on
the relationship, or on the licence element,
which several packages may share (``shared`` says how many). A record
also lists the source outcomes on the same three, of any field: an
outcome names none.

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
#: What the type of a licence element starts with.
LICENCE_TYPES = ("simplelicensing_", "expandedlicensing_")
Node = Mapping[str, Any]
#: The provenance entries of each licence field: its keys, one for each claim.
Entries = dict[str, list[dict[str, str]]]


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
    """The candidates of a conflict *statement*, each with its ``role``
    (``conflict/1``) or its ``status`` (``conflict/2``)."""
    listed = statement.get("candidate", statement.get("candidates", []))
    parts = sorted(
        f"{c.get('status', c.get('role'))}={short(c.get('value'))}"
        f" <- {short(c.get('source'))}"
        for c in listed
        if isinstance(c, dict)
    )
    return " || ".join(parts)


def _keys(entry: Mapping[str, Any]) -> dict[str, str]:
    """The keys of one provenance entry, each value :func:`short`; a source
    that agrees with a claim key by key (``agrees.0.source``)."""
    keys: dict[str, str] = {}
    for name, value in sorted(entry.items()):
        agrees = value if name == "agrees" and isinstance(value, list) else []
        if not agrees:
            keys[name] = short(value)
        for place, other in enumerate(agrees):
            held = other if isinstance(other, dict) else {"source": other}
            keys |= {f"agrees.{place}.{k}": short(v) for k, v in sorted(held.items())}
    return keys


def _licence_keys(statement: dict[str, Any]) -> Entries:
    """The provenance entries of each licence field of a fields statement:
    a fields/2 statement holds a claim, or a list of the claims of several
    sources, under "field" and an entry of today's form under "legacy"; a
    fields/1 statement holds them under "fields"."""
    found: Entries = {}
    for form in ("fields", "legacy", "field"):
        entries = statement.get(form)
        for name, held in entries.items() if isinstance(entries, dict) else ():
            each = held if isinstance(held, list) else [held]
            keys = [_keys(entry) for entry in each if isinstance(entry, dict)]
            if str(name).startswith("license") and keys:
                found[str(name)] = keys
    return found


def _annotations(
    nodes: Iterable[Node],
) -> tuple[dict[str, list[str]], dict[str, Entries], dict[str, list[str]]]:
    """The licence conflicts by subject, the provenance entries of each
    licence field (``license``, ``license_concluded``) by subject (an
    element, a relationship or a licence element), and the source outcomes
    by subject; what several Annotations of one subject give is joined, in
    the order written."""
    conflicts: dict[str, list[str]] = defaultdict(list)
    provenance: dict[str, Entries] = defaultdict(lambda: defaultdict(list))
    outcomes: dict[str, list[str]] = defaultdict(list)
    for node in nodes:
        if node.get("type") != "Annotation":
            continue
        statement = _statement(node)
        subject = str(node.get("subject"))
        if statement.get("kind") == "conflict" and statement.get("field") == "license":
            conflicts[subject].append(_conflict_line(statement))
        for field, claims in _licence_keys(statement).items():
            provenance[subject][field] += claims
        listed = statement.get("source_outcome")
        outcomes[subject] += map(short, listed if isinstance(listed, list) else [])
    return conflicts, provenance, outcomes


def _owners(subject: str, graph: _Graph) -> list[str]:
    """The elements a record of *subject*'s Annotation is for: a
    relationship's ``from``, each package that uses a licence element
    (none when none does), else the element itself."""
    node = graph.by_id.get(subject, {})
    if "relationshipType" in node:
        return [str(node.get("from"))]
    if not str(node.get("type")).startswith(LICENCE_TYPES):
        return [subject] if node else []
    users = {str(r.get("from")) for r in graph.relations if subject in r.get("to", [])}
    return sorted(users)


def _claims(
    role: str, value: str, where: str, field: str, claims: list[dict[str, str]]
) -> list[dict[str, Any]]:
    """One entry for each of *claims*; of several, each with its place, so
    that another order is a move."""
    entry = {"role": role, "value": value, "on": where, "field": field}
    if len(claims) == 1:
        return [{**entry, "keys": claims[0]}]
    return [{**entry, "keys": keys, "place": i} for i, keys in enumerate(claims)]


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
        "outcomes": [],
    }


def _licence_entries(
    relation: Node,
    by_id: Mapping[str, Node],
    provenance: Mapping[str, Entries],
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
            shared = users[licence] if where == "licence" else 1
            for field, claims in provenance.get(subject, {}).items():
                found = _claims(role, value, where, field, claims)
                entries += [{**entry, "shared": shared} for entry in found]
        yield role, value, entries


def _own_entries(fields: Entries) -> list[Any]:
    """The provenance an element's own Annotation gives its licence
    fields: the concluded one's is ``license_concluded`` in the form before
    the claim, else the claim of the ``license`` field that Pitloom made."""
    entries = []
    for field, claims in fields.items():
        for entry in _claims("declared", "", "element", field, claims):
            keys = entry["keys"]
            made = (keys.get("asserter"), keys.get("method"))
            if field.endswith("concluded") or made == ("sbom-tool", "synthesized"):
                entry["role"] = "concluded"
            entries.append({**entry, "value": keys.get("value", ""), "shared": 1})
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
    provenance: dict[str, Entries]
    outcomes: dict[str, list[str]]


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
    conflicts, provenance, outcomes = _annotations(nodes)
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
        outcomes=outcomes,
    )


def element_records(target: str, document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The element records of the SBOM *document* generated for *target*:
    one for each element with a licence, a licence conflict, a licence
    claim or a source outcome, and one for each root element whatever it
    has. Sorted by id."""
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
    for subject, outcomes in sorted(graph.outcomes.items()):
        for owner in _owners(subject, graph) if outcomes else ():
            fact(owner)["outcomes"].extend(outcomes)
    claimed = {s for s, fields in graph.provenance.items() if fields}
    own = {s for s in claimed if _owners(s, graph) == [s]}
    for spdx_id in sorted(graph.roots | set(facts) | own):
        record = fact(spdx_id)
        record["provenance"].extend(_own_entries(graph.provenance.get(spdx_id, {})))
        for key in ("declared", "concluded", "conflicts"):
            record[key].sort()
        record["provenance"].sort(key=lambda p: json.dumps(p, sort_keys=True))
    return sorted(facts.values(), key=lambda r: str(r["id"]))
