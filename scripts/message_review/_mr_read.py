# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read what a run said and what its SBOM records.

Lines are read with the catalogue's own reader
(:func:`pitloom.messages.trusted_message`), so a line that only looks coded
is not taken for one. The SBOM is read as plain JSON, not with Pitloom.

See also: ``_mr_check.py``, ``_mr_rules.py`` (what is compared).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from pitloom.messages import line_kind, trusted_message

__all__ = [
    "Facts",
    "Said",
    "claims_of",
    "facts_of",
    "read_annotations",
    "read_lines",
    "root_id",
    "stray_text",
]

_LEVELS = {"error": "ERROR", "warning": "WARNING", "notice": "INFO"}
_FENCE = re.compile(r"^::stop-commands::(\S+)$")
#: The command's own standard output, which the Action's step logs too.
_DATA = re.compile(r"^PITLOOM_[A-Z_]+=")
_ANNOTATION = re.compile(r"^::(error|warning|notice)::(.*)$")


@dataclass(frozen=True)
class Said:
    """One line: its level, its code (``""``: none), its kind as
    :func:`pitloom.messages.line_kind` reads it, and its text."""

    level: str
    code: str
    kind: str
    text: str


def _said(line: str) -> Said:
    message = trusted_message(line)
    level = line.split(": ", 1)[0]
    return Said(
        level if level in _LEVELS.values() else "",
        message.code if message else "",
        line_kind(line),
        line,
    )


def _logged(stderr: str) -> tuple[list[str], list[str]]:
    """The lines ``loom`` wrote and the lines the Action's step wrote after
    them; all are the first where there is no fence."""
    lines = stderr.splitlines()
    for start, line in enumerate(lines):
        fence = _FENCE.match(line)
        if fence:
            end = lines.index(f"::{fence[1]}::", start)
            held = [one for one in lines[start + 1 : end] if not _DATA.match(one)]
            return held, lines[end + 1 :]
    return lines, []


def read_lines(stderr: str, raised: dict[str, Any] | None) -> list[Said]:
    """Every line of a run, an exception as the ``ERROR:`` line it stands
    for, unless that line was printed too (the build hook does both)."""
    made = [_said(line) for line in _logged(stderr)[0] if line]
    if raised is not None and not any(
        line.level == "ERROR" and raised["text"] and raised["text"] in line.text
        for line in made
    ):
        text = raised["text"].splitlines()[0] if raised["text"] else ""
        code = raised["code"] or ""
        whole = f"ERROR: {text}"
        whole += "" if whole.endswith(f"[{code}]") or not code else f" [{code}]"
        read = _said(whole)
        kind = read.kind if read.code == code and code else "uncoded"
        made.append(Said("ERROR", code, kind, whole))
    return made


def read_annotations(stderr: str) -> list[str] | None:
    """The lines the Action's annotations stand for, ``None`` where the text
    is not of the Action."""
    logged, after = _logged(stderr)
    if not after and logged == stderr.splitlines():
        return None
    found = [_ANNOTATION.match(line) for line in after]
    return [f"{_LEVELS[one[1]]}: {one[2].replace('%25', '%')}" for one in found if one]


def stray_text(stderr: str) -> list[str]:
    """The lines of the Action's step that are neither in its fence nor a
    workflow command that annotates."""
    lines = stderr.splitlines()
    start = next((n for n, one in enumerate(lines) if _FENCE.match(one)), len(lines))
    after = _logged(stderr)[1]
    return [one for one in lines[:start] + after if one and not _ANNOTATION.match(one)]


@dataclass
class Facts:
    """What an SBOM states: its elements by id, the root package's id, the
    conflict records and the source outcomes."""

    elements: dict[str, dict[str, Any]] = field(default_factory=dict)
    root: str = ""
    document: str = ""
    claims: dict[str, list[tuple[str, dict[str, Any]]]] = field(default_factory=dict)
    conflicts: list[dict[str, Any]] = field(default_factory=list)
    outcomes: list[dict[str, str]] = field(default_factory=list)

    def named(self, name: str) -> list[dict[str, Any]]:
        """The packages named *name*."""
        return [
            one
            for one in self.elements.values()
            if one.get("name") == name and str(one["type"]).endswith("Package")
        ]

    def licences(self, package: str, relation: str) -> list[str]:
        """What the licence relationships *relation* of *package* go to, as
        text, sorted."""
        found = []
        for one in self.elements.values():
            if one.get("relationshipType") == relation and one["from"] == package:
                found += [self._licence(target) for target in one["to"]]
        return sorted(found)

    def _licence(self, target: str) -> str:
        element = self.elements.get(target, {})
        named = element.get("simplelicensing_customIdToUri", [])
        for one in named:
            if one.get("key") == element.get("simplelicensing_licenseExpression"):
                return self._licence(one["value"])
        for key in (
            "simplelicensing_licenseExpression",
            "simplelicensing_licenseText",
            "name",
        ):
            if element.get(key):
                return str(element[key])
        return target.rsplit("/", 1)[-1]


def _outcome(text: str) -> dict[str, str]:
    """A source outcome string as its keys and values."""
    parts = (part.split(": ", 1) for part in text.split(" | "))
    return {part[0]: part[1] for part in parts if len(part) == 2}


def _statement(facts: Facts, element: dict[str, Any]) -> None:
    try:
        said = json.loads(element.get("statement", ""))
    except ValueError:
        return
    if not isinstance(said, dict):
        return
    if said.get("kind") == "conflict":
        facts.conflicts.append({**said, "subject": element.get("subject", "")})
    fields = said.get("field")
    if isinstance(fields, dict):
        held = facts.claims.setdefault(str(element.get("subject")), [])
        for name, value in fields.items():
            some = value if isinstance(value, list) else [value]
            held += [(name, one) for one in some if isinstance(one, dict)]
    outcomes = said.get("source_outcome", [])
    if isinstance(outcomes, list):
        facts.outcomes += [_outcome(str(text)) for text in outcomes]


def _root(elements: dict[str, dict[str, Any]]) -> str:
    """The root of the document's root collection, or of the document."""
    for one in elements.values():
        if one["type"] == "SpdxDocument":
            roots = one.get("rootElement", [])
            for name in roots:
                inner = elements.get(name, {}).get("rootElement")
                if inner:
                    return str(inner[0])
            return str(roots[0]) if roots else ""
    return ""


def facts_of(text: str) -> Facts:
    """The facts of the SBOM *text*."""
    graph = json.loads(text).get("@graph", [])
    facts = Facts({one["spdxId"]: one for one in graph if "spdxId" in one})
    facts.root = _root(facts.elements)
    facts.document = next(
        (k for k, one in facts.elements.items() if one["type"] == "SpdxDocument"), "?"
    )
    for one in facts.elements.values():
        if one["type"] == "Annotation":
            _statement(facts, one)
    return facts


def claims_of(facts: Facts, element: str) -> list[tuple[str, dict[str, Any]]]:
    """The claims recorded about *element*, each with its field."""
    return facts.claims.get(element, [])


def root_id(text: str) -> str:
    """The id of the root package of the SBOM *text*."""
    return facts_of(text).root
