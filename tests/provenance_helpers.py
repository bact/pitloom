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

from pitloom.core.claim import parse_claim_string
from pitloom.core.provenance import (
    escape_provenance_comment_part,
    sanitize_provenance_text,
)
from pitloom.core.untrusted_text import DISPLAY_CONTROLS

_COMMENT_PREFIX = "Metadata provenance/1: "
#: The field provenance schema of 0.25.2, and the start of its comment line.
OLD_FIELDS_SCHEMA = "https://pitloom.dev/provenance/fields/1"
_OLD_COMMENT_PREFIX = "Metadata provenance: "

#: ``(where, field, sorted keys)`` of one provenance entry.
Shape = list[tuple[str, str, tuple[str, ...]]]


def old_note(text: str) -> str:
    """*text* as one note segment of the old string form, as 0.25.2 wrote it:
    after ``Note: `` when it holds a ``:``. Nothing in Pitloom writes or
    reads one now."""
    shown = sanitize_provenance_text(text)
    return f"Note: {shown}" if ":" in shown else shown


def old_comment(provenance: dict[str, str]) -> str:
    """The comment line an earlier release wrote of *provenance*, strings of
    the old form."""
    shown = escape_provenance_comment_part
    parts = (f"{shown(f, field=True)}: {shown(s)}" for f, s in provenance.items())
    return _OLD_COMMENT_PREFIX + "; ".join(parts)


def _old_entry(value: str) -> dict[str, str]:
    """The entry 0.25.2 wrote of *value*, a string of the old form with no
    segment but a source, a field, an evidence level and notes."""
    keys = {"Source": "source", "Field": "location", "Evidence": "evidence"}
    entry: dict[str, str] = {}
    for segment in value.split(" | "):
        key, _, held = segment.partition(": ")
        if key in keys:
            entry[keys[key]] = held
        else:
            note = segment.removeprefix("Note: ")
            entry["note"] = " | ".join(filter(None, (entry.get("note"), note)))
    return entry


def old_statement(provenance: dict[str, str]) -> str:
    """The ``fields`` statement 0.25.2 wrote of *provenance*, strings of the
    old form, the notes of one joined."""
    entries = {f: _old_entry(s) for f, s in provenance.items()}
    statement = {"schema": OLD_FIELDS_SCHEMA, "kind": "fields", "fields": entries}
    return json.dumps(statement, ensure_ascii=False)


def _graph(sbom: str) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return graph


def statement_entries(statement: object) -> dict[str, Any]:
    """Every claim record of a ``fields`` statement, by field. Anything
    else: ``{}``."""
    if not isinstance(statement, dict) or statement.get("kind") != "fields":
        return {}
    found = statement.get("field")
    return dict(found) if isinstance(found, dict) else {}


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
    """The entries of every provenance Annotation."""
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
            if line.startswith(_COMMENT_PREFIX):
                for entry in line[len(_COMMENT_PREFIX) :].split("; "):
                    field, _, text = entry.partition(": ")
                    out.append((field, text))
    return out


def _tables(held: Any) -> list[dict[str, Any]]:
    """The tables of one field: several claims, or one entry."""
    return held if isinstance(held, list) else [held]


def _segment_keys(text: str) -> tuple[str, ...]:
    """The sorted keys of the segments of *text*, a claim string,
    lower-cased; of a segment with no key, its text."""
    parts = (part.partition(": ")[0] for part in text.split(" | "))
    return tuple(sorted(part.lower() for part in parts))


def source_label(entry: str) -> str:
    """The label of the source of *entry*, a claim string, as given."""
    source = parse_claim_string(entry, field="").claim.source
    assert source is not None
    return source.label


def provenance_shape(sbom: str) -> Shape:
    """The key set of every provenance entry of *sbom*: from the Annotations
    (the keys of each field's table) and from the comments (the key of each
    segment), sorted."""
    shape: Shape = [
        ("annotation", field, tuple(sorted(table)))
        for fields in _annotation_fields(sbom)
        for field, held in fields.items()
        for table in _tables(held)
    ]
    shape += [
        ("comment", field, _segment_keys(text))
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
    """The sorted keys of each provenance string, in order."""
    return [_segment_keys(text) for text in strings]


def assert_escaped(texts: list[str], expected: str) -> None:
    """*expected* (a hostile name, sanitised) is among *texts*, and no text
    holds a display control (other than a line break or TAB) unescaped."""
    assert any(expected in text for text in texts), (expected, texts)
    for text in texts:
        assert not DISPLAY_CONTROLS & set(text) - {"\n", "\r", "\t"}, text
