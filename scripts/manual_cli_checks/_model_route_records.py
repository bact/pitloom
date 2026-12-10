# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What one route writes about one model, read as data for check 3: the
``ai_AIPackage`` (ids aside) with its provenance comment lines taken out,
each provenance entry and source outcome of its comment and of its
statements (Annotations whose subject is the model; a ``fields/2`` one
parsed into claims and outcomes, any other kept as JSON data), the run
record of the document, and the ``software_Sbom`` elements rooted at the
model.

See also: ``_model_routes.py`` (the comparison of two routes).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from _harness import CheckFailed, ai_packages_by_name, expect

from pitloom.assemble.spdx3._provenance_comment import (
    read_provenance_comment_line,
    read_source_outcome_line,
)
from pitloom.core.claim import (
    Claim,
    ParsedClaim,
    SourceOutcome,
    fields_statement_version,
    parse_fields_statement_v2,
    parse_outcome_string,
)

#: One entry of a model's provenance: a claim, a legacy entry's text (a
#: comment line) or data (a statement), a stand-in technique, a source
#: outcome, or a statement of another kind as its JSON data.
Entry = Claim | SourceOutcome | str | dict[str, Any]


@dataclass
class ModelRecords:
    """One route's records of one model: *facts* (the element, ids aside,
    its comment without the provenance lines), *entries* by key in the
    order written, the *run* record (``None`` when absent), the
    ``software_sbomType`` of each Sbom rooted at the model, sorted, and the
    names of the *files* it contains."""

    facts: dict[str, Any]
    entries: dict[str, list[Entry]] = field(default_factory=dict)
    run: dict[str, Any] | None = None
    sboms: list[tuple[str, ...]] = field(default_factory=list)
    files: frozenset[str] = frozenset()

    def add(self, key: str, entry: Entry) -> None:
        """Append *entry* under *key*."""
        self.entries.setdefault(key, []).append(entry)


def _outcome(text: str, where: str) -> SourceOutcome:
    """The source outcome *text* holds; fail on any problem."""
    parsed = parse_outcome_string(text)
    if parsed.outcome is None or parsed.problems:
        raise CheckFailed(f"{where}: unreadable source outcome {text!r}")
    return parsed.outcome


def _comment(records: ModelRecords, comment: str) -> None:
    """The provenance and outcome lines of *comment* into *records*; the
    other lines stay in its facts."""
    kept: list[str] = []
    for line in comment.split("\n"):
        outcome = read_source_outcome_line(line)
        if outcome is not None:
            records.add("comment source_outcome", _outcome(outcome, "comment"))
            continue
        found = read_provenance_comment_line(line)
        if found is None:
            kept.append(line)
            continue
        for part in found.parts:
            name, _, text = part.partition(": ")
            read = found.entry(text)
            if isinstance(read, ParsedClaim):
                expect(not read.problems, f"{name}: unreadable claim {text!r}")
            entry = read.claim if isinstance(read, ParsedClaim) else read
            records.add(f"comment {found.prefix}{name}", entry)
    records.facts["comment"] = "\n".join(kept)


def _fields(records: ModelRecords, statement: dict[str, Any]) -> None:
    """A ``fields/2`` *statement*'s claims, legacy entries, stand-ins and
    outcomes into *records*; fail on any problem."""
    parsed = parse_fields_statement_v2(statement)
    expect(not parsed.problems, f"fields statement problems: {parsed.problems}")
    for name, claim in sorted(parsed.claims.items()):
        records.add(f"statement field {name}", claim.claim)
    for name, claims in sorted(parsed.claim_lists.items()):
        for one in claims:
            records.add(f"statement field {name}", one.claim)
    for name, legacy in sorted(parsed.legacy.items()):
        records.add(f"statement legacy {name}", dict(legacy))
    for name, technique in sorted(parsed.stand_ins.items()):
        records.add(f"statement stand_in {name}", str(technique))
    for outcome in parsed.outcomes:
        if outcome.outcome is not None:
            records.add("statement source_outcome", outcome.outcome)


def _statement(element: dict[str, Any]) -> dict[str, Any] | None:
    """The JSON object an Annotation *element* states; ``None`` for text."""
    try:
        data = json.loads(str(element.get("statement", "")))
    except ValueError:
        return None
    return dict(data) if isinstance(data, dict) else None


def model_records(graph: list[dict[str, Any]], name: str) -> ModelRecords:
    """The records of the model named *name* in *graph*."""
    model_id = next(
        e["spdxId"]
        for e in graph
        if e.get("type") == "ai_AIPackage" and e.get("name") == name
    )
    documents = {e["spdxId"] for e in graph if e.get("type") == "SpdxDocument"}
    records = ModelRecords(facts=dict(ai_packages_by_name(graph)[name]))
    _comment(records, str(records.facts.get("comment", "")))
    for element in graph:
        kind, subject = element.get("type"), element.get("subject")
        if kind == "software_Sbom" and model_id in element.get("rootElement", []):
            records.sboms.append(tuple(element.get("software_sbomType", [])))
        if kind != "Annotation" or subject not in {model_id, *documents}:
            continue
        statement = _statement(element)
        if subject in documents:
            if statement is not None and statement.get("kind") == "run":
                expect(records.run is None, "two run records")
                records.run = statement
        elif statement is None:
            records.add("statement text", str(element.get("statement")))
        elif fields_statement_version(statement) == 2:
            _fields(records, statement)
        else:
            records.add(f"statement {statement.get('kind')}", statement)
    records.sboms.sort()
    records.files = _contained_files(graph, model_id)
    return records


def _contained_files(graph: list[dict[str, Any]], model_id: str) -> frozenset[str]:
    """The names of the ``software_File`` elements the model contains: the
    member path a route holds for the model's file."""
    names = {
        e["spdxId"]: e.get("name") for e in graph if e.get("type") == "software_File"
    }
    return frozenset(
        str(names[target])
        for e in graph
        if e.get("relationshipType") == "contains" and e.get("from") == model_id
        for target in e.get("to", [])
        if target in names
    )
