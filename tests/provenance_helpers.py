# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read the provenance of a serialised SPDX 3 document: what a benign and a
hostile run of one surface must agree on.

A provenance string is split on ``|`` into ``Key: value`` segments, and a
consumer acts on the keys it finds (``Evidence``, ``Source``). So a hostile
external name must leave the *key set* of every entry as a benign run has it.

See also: tests/test_provenance_hostile_project.py (the project surfaces).
"""

from __future__ import annotations

import json
from typing import Any

from pitloom.core.claim import FIELDS_SCHEMA_V2
from pitloom.core.provenance import (
    escape_provenance_comment_part,
    parse_provenance_value,
    provenance_notes,
    sanitize_provenance_text,
)
from pitloom.core.untrusted_text import DISPLAY_CONTROLS

_COMMENT_PREFIXES = ("Metadata provenance: ", "Metadata provenance/2: ")

#: ``(where, field, sorted keys)`` of one provenance entry.
Shape = list[tuple[str, str, tuple[str, ...]]]


def old_note(text: str) -> str:
    """*text* as one note segment of the old string form, as 0.25.2 wrote it:
    after ``Note: `` when it holds a ``:``. Nothing in Pitloom writes one
    now; a merge and the credential check still meet it."""
    shown = sanitize_provenance_text(text)
    return f"Note: {shown}" if ":" in shown else shown


def old_comment(provenance: dict[str, str]) -> str:
    """The comment line an earlier release wrote of *provenance*, strings of
    the old form."""
    shown = escape_provenance_comment_part
    parts = (f"{shown(f, field=True)}: {shown(s)}" for f, s in provenance.items())
    return _COMMENT_PREFIXES[0] + "; ".join(parts)


def old_statement(provenance: dict[str, str]) -> str:
    """The ``fields`` statement of *provenance*, strings of the old form, each
    note of one an item of its list."""
    entries: dict[str, Any] = {}
    for field, value in provenance.items():
        entries[field] = {**parse_provenance_value(value)}
        if notes := provenance_notes(value):
            entries[field]["note"] = notes
    statement = {"schema": FIELDS_SCHEMA_V2, "kind": "fields", "legacy": entries}
    return json.dumps(statement, ensure_ascii=False)


def _graph(sbom: str) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return graph


def statement_entries(statement: object) -> dict[str, Any]:
    """Every entry of a ``fields`` statement of either version, by field:
    version 1's ``fields``; version 2's claim records (``field``) and
    entries of today's form (``legacy``). Anything else: ``{}``."""
    if not isinstance(statement, dict) or statement.get("kind") != "fields":
        return {}
    entries: dict[str, Any] = {}
    for name in ("fields", "field", "legacy"):
        found = statement.get(name)
        if isinstance(found, dict):
            entries.update(found)
    return entries


def licence_claims(graph: list[dict[str, Any]], package: str) -> list[dict[str, Any]]:
    """The claims of the ``license`` entry of *package*, in order."""
    found: list[dict[str, Any]] = []
    for element in graph:
        if element.get("type") == "Annotation" and element["subject"] == package:
            if element["statement"].startswith("{"):  # else not Pitloom's
                fields = json.loads(element["statement"]).get("field")
                held = fields.get("license", []) if isinstance(fields, dict) else []
                found += held if isinstance(held, list) else [held]
    return found


def conclusion_rules(claims: list[dict[str, Any]]) -> list[str | None]:
    """The ``rule`` of each of *claims* that says Pitloom concluded one."""
    return [c.get("rule") for c in claims if c["asserter"] == "sbom-tool"]


def _annotation_fields(sbom: str) -> list[dict[str, Any]]:
    """The entries of every provenance Annotation (both maps)."""
    out: list[dict[str, Any]] = []
    for element in _graph(sbom):
        if element.get("type") == "Annotation":
            entries = statement_entries(json.loads(element["statement"]))
            if entries:
                out.append(entries)
    return out


def _comment_entries(sbom: str) -> list[tuple[str, str]]:
    """``(field, provenance string)`` of every entry of every provenance
    line of a comment (entries are separated by ``"; "``); a model's comment
    has its notes on the lines before."""
    out: list[tuple[str, str]] = []
    for element in _graph(sbom):
        comment = element.get("comment")
        lines = comment.splitlines() if isinstance(comment, str) else []
        for line in lines:
            prefix = next((p for p in _COMMENT_PREFIXES if line.startswith(p)), "")
            if prefix:
                for entry in line[len(prefix) :].split("; "):
                    field, _, text = entry.partition(": ")
                    out.append((field, text))
    return out


def _tables(held: Any) -> list[dict[str, Any]]:
    """The tables of one field: several claims, or one entry."""
    return held if isinstance(held, list) else [held]


def provenance_shape(sbom: str) -> Shape:
    """The key set of every provenance entry of *sbom*: from the Annotations
    (the keys of each field's table) and from the comments (the keys
    :func:`~pitloom.core.provenance.parse_provenance_value` finds), sorted."""
    shape: Shape = [
        ("annotation", field, tuple(sorted(table)))
        for fields in _annotation_fields(sbom)
        for field, held in fields.items()
        for table in _tables(held)
    ]
    shape += [
        ("comment", field, tuple(sorted(parse_provenance_value(text))))
        for field, text in _comment_entries(sbom)
    ]
    return sorted(shape)


def provenance_texts(sbom: str) -> list[str]:
    """Every text a provenance entry of *sbom* holds: the values of the
    Annotation tables and the comment entries."""
    texts = [
        value
        for fields in _annotation_fields(sbom)
        for held in fields.values()
        for table in _tables(held)
        for value in table.values()
        if isinstance(value, str)
    ]
    return texts + [text for _, text in _comment_entries(sbom)]


def keys_of(strings: list[str]) -> list[tuple[str, ...]]:
    """The sorted key set of each provenance string, in order."""
    return [tuple(sorted(parse_provenance_value(text))) for text in strings]


def assert_escaped(texts: list[str], expected: str) -> None:
    """*expected* (a hostile name, sanitised) is among *texts*, and no text
    holds a display control (other than a line break or TAB) unescaped."""
    assert any(expected in text for text in texts), (expected, texts)
    for text in texts:
        assert not DISPLAY_CONTROLS & set(text) - {"\n", "\r", "\t"}, text
