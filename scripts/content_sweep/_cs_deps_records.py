# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the dependency sweep reads from one SBOM (``--dependencies``).

For every package (the main package and each dependency, by ``spdxId``):
its properties but ``comment``; every entry of its ``fields`` provenance
statements (several Annotations of one package merged), keyed by the map
(``field``: claim records; ``legacy``: old-form entries; ``stand_in``) and
the field; its ``source_outcome`` list; the entries of its comment lines
(``Metadata provenance: ``, ``Metadata provenance/1: ``) and its other
comment lines (``Source outcome/1: ``); its conflict records with every
candidate. For the rest of the graph: every element but an Annotation by
id, as JSON (relationships with their scope, comment and completeness),
so a moved id or a changed edge is seen.

See also: ``_cs_deps_classify.py`` (the compare),
``_cs_project_records.py`` (the comment parser it shares).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from _cs_conflict_form import candidates_of, conflict_field
from _cs_project_records import COMMENT_LINES, CONFLICT_KIND, FIELDS_KIND

__all__ = ["OUTCOME_MAP", "PackageView", "SbomView", "read_sbom_view"]

#: The key a source outcome list is kept under, as a map of its own.
OUTCOME_MAP = "source_outcome"
_SKIPPED_KEYS = ("creationInfo", "comment")
#: Where one entry of a comment line starts: ``; key: `` with a key of
#: name characters (a requirement's ``; extra == `` and a note's
#: ``Version resolved: `` are no key).
_ENTRY = re.compile(r"(?:^|; )([A-Za-z_][A-Za-z0-9_.]*): ")


def comment_entries(comment: str) -> dict[tuple[str, str], list[str]]:
    """The entries of the provenance lines of *comment* by line (``v1``,
    ``v2``) and field; any other line under ``("other", "")``."""
    out: dict[tuple[str, str], list[str]] = {}
    for line in comment.split("\n"):
        for name, prefix in COMMENT_LINES:
            if line.startswith(prefix):
                body = line[len(prefix) :]
                starts = list(_ENTRY.finditer(body))
                for index, match in enumerate(starts):
                    end = starts[index + 1].start() if index + 1 < len(starts) else None
                    out.setdefault((name, match.group(1)), []).append(
                        body[match.end() : end]
                    )
                break
        else:
            out.setdefault(("other", ""), []).append(line)
    return out


@dataclass
class PackageView:
    """What one SBOM says of one package. Values are JSON text (sorted
    keys), so that two views compare as strings."""

    name: str = ""
    main: bool = False
    #: Properties but ``comment`` and ``creationInfo``, by key.
    props: dict[str, str] = field(default_factory=dict)
    #: ``(map, field)`` -> the entry as JSON text (``map``: ``field``,
    #: ``legacy``, ``stand_in``; ``source_outcome`` with field ``""``).
    statement: dict[tuple[str, str], str] = field(default_factory=dict)
    #: ``(line, field)`` -> the entry texts of the comment lines.
    comment: dict[tuple[str, str], list[str]] = field(default_factory=dict)
    #: ``field`` -> the candidates of its conflict record, as JSON text.
    conflicts: dict[str, str] = field(default_factory=dict)


@dataclass
class SbomView:
    """One SBOM: its packages by id and every other element but an
    Annotation, by id, as JSON text."""

    packages: dict[str, PackageView] = field(default_factory=dict)
    elements: dict[str, str] = field(default_factory=dict)


def _dump(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=True)


def _statement(node: dict[str, Any]) -> dict[str, Any]:
    try:
        loaded = json.loads(node.get("statement", ""))
    except ValueError:
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _read_fields(view: PackageView, said: dict[str, Any]) -> None:
    for name, entries in said.items():
        if name in ("kind", "schema"):
            continue
        if isinstance(entries, dict):
            for key, entry in entries.items():
                view.statement[(name, key)] = _dump(entry)
        elif isinstance(entries, list):
            for entry in entries:
                view.statement[(name, str(entry))] = _dump(entry)


def _package(node: dict[str, Any], root: str) -> PackageView:
    view = PackageView(name=str(node.get("name", "")), main=node["spdxId"] == root)
    for key, value in node.items():
        if key not in _SKIPPED_KEYS:
            view.props[key] = _dump(value)
    comment = node.get("comment")
    if isinstance(comment, str):
        view.comment = comment_entries(comment)
    return view


def read_sbom_view(document: dict[str, Any]) -> SbomView:
    """The :class:`SbomView` of the SBOM *document* (a loaded JSON-LD)."""
    graph = [n for n in document.get("@graph", []) if isinstance(n, dict)]
    roots = [n for n in graph if n.get("type") == "software_Sbom"]
    root = roots[0]["rootElement"][0] if roots and roots[0].get("rootElement") else ""
    sbom = SbomView()
    for node in graph:
        if node.get("type") in ("software_Package", "ai_AIPackage"):
            sbom.packages[node["spdxId"]] = _package(node, root)
    for node in graph:
        ident = node.get("spdxId") or node.get("@id") or ""
        if node.get("type") == "Annotation":
            subject = node.get("subject")
            said = _statement(node)
            if subject in sbom.packages and said.get("kind") == FIELDS_KIND:
                _read_fields(sbom.packages[subject], said)
                continue
            if subject in sbom.packages and said.get("kind") == CONFLICT_KIND:
                found = sbom.packages[subject].conflicts
                name = conflict_field(said)
                held = json.loads(found.get(name, "[]"))
                found[name] = _dump(held + candidates_of(said))
                continue
            # Any other Annotation is compared by what it says, not its id.
            sbom.elements[f"Annotation[{subject}|{_dump(said)}]"] = ""
            continue
        if ident not in sbom.packages:
            sbom.elements[ident] = _dump(node)
    return sbom
