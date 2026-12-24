# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence conflict record of a package: the one wanted, written by hand,
and what an SBOM lacks of it.

:func:`missing` compares, and also holds the record against the licence
relationships of the same package: a candidate that stands names the element
its relationship points at, and every such element has a candidate.

See also: test_licence_conflict_records.py (the cases) and
tests/_root_licence.py (the projects they are made of).
"""

from __future__ import annotations

import json
from itertools import combinations
from typing import Any, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.conflict import parse_conflict_statement

DECLARED = cm.DECLARED_LICENSE_SLOT
CONCLUDED = cm.CONCLUDED_LICENSE_SLOT

_KINDS = {"hasDeclaredLicense": DECLARED, "hasConcludedLicense": CONCLUDED}
#: The individual a statement names by its IRI, as JSON-LD shortens it.
_NO_LICENCE = {
    "expandedlicensing_NoneLicense": (
        "https://spdx.org/rdf/3.0.1/terms/ExpandedLicensing/NoneLicense"
    )
}
#: How a licence text is matched, as its candidate says it.
_MATCHED = {"method": cm.MATCHED, "technique": cm.TECHNIQUE_LICENSE_TEXT}


class Side(NamedTuple):
    """One candidate, by the keys the cases are about."""

    value: str
    status: str
    slot: str | None = None
    #: The label of its source; ``caller`` for a library caller, whose label
    #: is a file of the tests; ``None`` for a licence Pitloom composed.
    source: str | None = None
    asserter: str = cm.ORIGINATOR
    rule: str | None = None
    #: Why it was shut out, or what its source gave for no licence.
    why: str | None = None
    #: The sources that state the same licence.
    agrees: tuple[str, ...] = ()
    #: Whether it was matched from a licence text.
    matched: bool = False
    note: str | None = None


class Wanted(NamedTuple):
    """The one record of a package's licence."""

    sides: tuple[Side, ...]
    rules: dict[str, str]
    #: Each graded pair, by the two values.
    grades: dict[frozenset[str], str]
    no_conclusion: str | None


def stands(value: str, source: str, **more: Any) -> Side:
    """A licence declared beside others."""
    return Side(value, cm.COEXISTING, DECLARED, source, **more)


def kept(value: str, source: str, **more: Any) -> Side:
    """The one licence declared, over one or more passed over."""
    rule = cm.RULE_SOURCE_ORDER
    return Side(value, cm.SELECTED, DECLARED, source, rule=rule, **more)


def passed(value: str, source: str, **more: Any) -> Side:
    """A licence, or a value that names none, that is not declared."""
    return Side(value, cm.PASSED_OVER, None, source, **more)


def concluded(value: str, rule: str) -> Side:
    """The licence Pitloom concludes."""
    return Side(value, cm.SELECTED, CONCLUDED, None, cm.SBOM_TOOL, rule)


def graded(*values: str, grade: str = cm.COMPATIBLE) -> dict[frozenset[str], str]:
    """Each pair of *values*, the licences that stand, as *grade*."""
    return {frozenset(pair): grade for pair in combinations(values, 2)}


def differ(
    *sides: Side,
    grades: dict[frozenset[str], str] | None = None,
    reason: str = cm.NO_CONCLUSION_DIFFERS,
) -> Wanted:
    """*sides*, of which none is concluded for *reason*; the rule of the
    declared slot is ``source-order`` when one gave way to it."""
    ordered = any(side.rule == cm.RULE_SOURCE_ORDER for side in sides)
    rules = {DECLARED: cm.RULE_SOURCE_ORDER} if ordered else {}
    return Wanted(sides, rules, grades or {}, reason)


def _side(found: dict[str, Any]) -> Side:
    source = found.get("source")
    return Side(
        found["value"],
        found["status"],
        found.get("slot"),
        "caller" if found.get("kind") == cm.KIND_CALLER else source,
        found.get("asserter", ""),
        found.get("rule"),
        found.get("eligibility_rule") or found.get("reason"),
        tuple(one["source"] for one in found.get("agrees", ())),
        _MATCHED.items() <= found.items(),
        found.get("note"),
    )


def licence_records(
    graph: list[dict[str, Any]], package: str
) -> list[tuple[str, dict[str, Any]]]:
    """The conflict records of the licence of *package*, with their ids."""
    noted = (
        (e["spdxId"].rpartition("#")[2], json.loads(e["statement"]))
        for e in graph
        if e["type"] == "Annotation"
        and e["subject"] == package
        and e["statement"].startswith("{")
    )
    return [
        (ident, said)
        for ident, said in noted
        if said.get("kind") == cm.CONFLICT_KIND and said["field"] == cm.LICENSE_FIELD
    ]


def _unlinked(
    graph: list[dict[str, Any]], package: str, candidates: list[dict[str, Any]]
) -> list[str]:
    """Where the candidates that stand and the licence relationships of
    *package* do not name the same elements."""
    related: dict[str, set[str]] = {slot: set() for slot in _KINDS.values()}
    for rel in graph:
        if rel["type"] == "Relationship" and rel["from"] == package:
            if rel["relationshipType"] in _KINDS:
                ends = {_NO_LICENCE.get(one, one) for one in rel["to"]}
                related[_KINDS[rel["relationshipType"]]].update(ends)
    said = [
        f"ref of {one['value']!r}, passed over"
        for one in candidates
        if one["status"] == cm.PASSED_OVER and "ref" in one
    ]
    for slot, targets in related.items():
        named = {str(one.get("ref")) for one in candidates if one.get("slot") == slot}
        if named != targets:
            said.append(f"refs of {slot}: {sorted(named)}, not {sorted(targets)}")
    return said


def _graded_in(record: dict[str, Any]) -> dict[frozenset[str], str]:
    values = [one["value"] for one in record["candidate"]]
    return {
        frozenset(values[place] for place in one["pair"]): one["grade"]
        for one in record.get("grade", ())
    }


def missing(
    graph: list[dict[str, Any]], package: str, wanted: Wanted | None
) -> list[str]:
    """What the SBOM *graph* lacks of *wanted*, the one licence conflict
    record of *package* (``None``: no record), or has beyond it, one line
    each; empty when it is as wanted."""
    records = licence_records(graph, package)
    if wanted is None:
        return [f"a record {ident} of no conflict" for ident, _ in records]
    said = [] if len(records) == 1 else [f"{len(records)} records, not 1"]
    if not any(record["schema"] == cm.CONFLICT_SCHEMA for _, record in records):
        said += [f"no {one}" for one in wanted.sides]
    for ident, record in records:
        if record["schema"] != cm.CONFLICT_SCHEMA:
            said.append(f"{ident} is {record['schema'].rpartition('/provenance/')[2]}")
            continue
        if not ident.startswith("Annotation-conflict-"):
            said.append(f"id {ident}")
        said += [str(one) for one in parse_conflict_statement(record).problems]
        found = [_side(one) for one in record["candidate"]]
        said += [f"no {one}" for one in wanted.sides if one not in found]
        said += [f"not wanted: {one}" for one in found if one not in wanted.sides]
        for key, value, want in (
            ("rule", record.get("rule", {}), wanted.rules),
            ("grade", _graded_in(record), wanted.grades),
            ("no_conclusion", record.get("no_conclusion"), wanted.no_conclusion),
        ):
            if value != want:
                said.append(f"{key} {value}, not {want}")
        said += _unlinked(graph, package, record["candidate"])
    return said
