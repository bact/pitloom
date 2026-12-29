# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the project-metadata sweep reads from one SBOM (``--project``).

For the main package (the root of the ``software_Sbom``): every property
but its comment; the entries of its ``fields`` provenance statement
(``field``: claim records, a field's value one record or a list;
``legacy``: old-form entries; any other map, such as ``stand_in``); the
entries of its comment lines (``Metadata provenance: `` and
``Metadata provenance/1: ``, parts joined by ``; ``); its conflict
records with every candidate; and its other Annotations. For the rest of
the graph: every element by id, an Annotation keyed by what it says
(subject, statement kind, field) rather than by its number, so that a
renumbered Annotation is told apart from a changed one, and any reference
to an Annotation's id replaced by that key.

See also: ``_cs_project_classify.py`` (the compare), ``_cs_facts.py``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from _cs_conflict_form import candidates_of, conflict_field

__all__ = ["View", "comment_entries", "read_view"]

FIELDS_KIND = "fields"
CONFLICT_KIND = "conflict"
CLAIMS_MAP = "field"
LEGACY_MAP = "legacy"
#: The two comment lines, by the name their entries are kept under.
COMMENT_LINES = (("v1", "Metadata provenance: "), ("v2", "Metadata provenance/1: "))
#: Where one entry of a comment line starts: ``; key: Word: ``.
_ENTRY = re.compile(r"(?:^|; )([^:;]+): (?=[A-Z][A-Za-z -]*: )")
#: The id of a numbered Annotation: of its kind, or (0.25.2) of none.
_ANNOTATION_ID = re.compile(r"#(?:Annotation(?:-[a-z]+)*|RunRecord)-\d+$")
_SKIPPED_KEYS = ("creationInfo",)


@dataclass
class View:
    """What one SBOM says, as read for the sweep. Values are JSON text
    (sorted keys) so that two views compare as strings."""

    root: str = ""
    #: The main package's properties but ``comment``, by key.
    props: dict[str, str] = field(default_factory=dict)
    #: ``(line, field)`` -> the entry texts of the comment lines
    #: (``line``: ``v1``, ``v2``); other comment lines under ``("other", "")``.
    comment: dict[tuple[str, str], list[str]] = field(default_factory=dict)
    #: ``(map, field)`` -> the entry of the fields statement (``map``:
    #: ``field``, ``legacy``, ``stand_in`` ...), as parsed JSON.
    statement: dict[tuple[str, str], Any] = field(default_factory=dict)
    #: ``field`` -> the candidates of its conflict record, as parsed JSON.
    conflicts: dict[str, Any] = field(default_factory=dict)
    #: Every element but the main package and its fields and conflict
    #: Annotations, by id (an Annotation by its key), as JSON text.
    elements: dict[str, str] = field(default_factory=dict)
    #: An Annotation's key -> its id.
    annotations: dict[str, str] = field(default_factory=dict)
    #: The ids of every element of the graph but an Annotation.
    ids: set[str] = field(default_factory=set)
    #: A dependency package's id -> its fields statement entries, as JSON.
    dependencies: dict[str, str] = field(default_factory=dict)


def comment_entries(comment: str) -> dict[tuple[str, str], list[str]]:
    """The entries of the provenance lines of *comment*, by line and field
    (an entry may repeat a field: each text is kept, in order); any other
    line under ``("other", "")``."""
    out: dict[tuple[str, str], list[str]] = {}
    for line in comment.split("\n"):
        for name, prefix in COMMENT_LINES:
            if line.startswith(prefix):
                _line_entries(name, line[len(prefix) :], out)
                break
        else:
            out.setdefault(("other", ""), []).append(line)
    return out


def _line_entries(name: str, body: str, out: dict[tuple[str, str], list[str]]) -> None:
    """Add the entries of the provenance line *name*'s *body* to *out*, by
    field; a body with no entry under ``(name, "")``."""
    starts = list(_ENTRY.finditer(body))
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else None
        out.setdefault((name, match.group(1)), []).append(body[match.end() : end])
    if not starts:
        out.setdefault((name, ""), []).append(body)


def _dump(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=True)


def _statement(node: dict[str, Any]) -> dict[str, Any]:
    try:
        loaded = json.loads(node.get("statement", ""))
    except ValueError:
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _annotation_keys(graph: list[dict[str, Any]]) -> dict[str, str]:
    """An Annotation's id -> a key naming its subject, the kind of its
    statement and its field (a number added when two share one)."""
    seen: dict[str, int] = {}
    keys = {}
    for node in graph:
        ident = node.get("spdxId", "")
        if node.get("type") != "Annotation" or not _ANNOTATION_ID.search(ident):
            continue
        said = _statement(node)
        # A conflict record names its field; a fields statement holds a map.
        named = said.get("field")
        if said.get("kind") == CONFLICT_KIND:
            named = conflict_field(said)
        parts = (
            node.get("subject", ""),
            node.get("annotationType", ""),
            said.get("kind", ""),
            named if isinstance(named, str) else "",
        )
        base = f"Annotation[{'|'.join(map(str, parts))}]"
        seen[base] = seen.get(base, 0) + 1
        keys[ident] = base if seen[base] == 1 else f"{base}#{seen[base]}"
    return keys


def _renamed(value: Any, keys: dict[str, str]) -> Any:
    """*value* with every Annotation id replaced by its key."""
    if isinstance(value, str):
        return keys.get(value, value)
    if isinstance(value, list):
        return [_renamed(item, keys) for item in value]
    if isinstance(value, dict):
        return {k: _renamed(v, keys) for k, v in value.items()}
    return value


def _read_root(view: View, node: dict[str, Any], keys: dict[str, str]) -> None:
    for key, value in node.items():
        if key == "comment" and isinstance(value, str):
            view.comment = comment_entries(value)
        elif key not in _SKIPPED_KEYS:
            view.props[key] = _dump(_renamed(value, keys))


def _read_statement(view: View, said: dict[str, Any]) -> None:
    for name, entries in said.items():
        if name in ("kind", "schema"):
            continue
        if isinstance(entries, dict):
            for key, entry in entries.items():
                view.statement[(name, key)] = entry
        else:
            view.statement[(name, "")] = entries


def _dependency_entries(graph: list[dict[str, Any]], root: str) -> dict[str, str]:
    """A package's id -> its fields statement entries and provenance
    comment, for each package but *root*."""
    packages = {
        n["spdxId"]: n.get("comment", "")
        for n in graph
        if n.get("type") == "software_Package" and n.get("spdxId") != root
    }
    said: dict[str, Any] = {}
    for node in graph:
        if node.get("type") == "Annotation" and node.get("subject") in packages:
            statement = _statement(node)
            if statement.get("kind") == FIELDS_KIND:
                said[node["subject"]] = statement
    return {
        ident: _dump({"statement": said.get(ident), "comment": comment})
        for ident, comment in packages.items()
    }


def read_view(document: dict[str, Any]) -> View:
    """The :class:`View` of the SBOM *document* (a loaded JSON-LD)."""
    graph = [n for n in document.get("@graph", []) if isinstance(n, dict)]
    view = View()
    roots = [n for n in graph if n.get("type") == "software_Sbom"]
    if roots and roots[0].get("rootElement"):
        view.root = roots[0]["rootElement"][0]
    keys = _annotation_keys(graph)
    view.annotations = {key: ident for ident, key in keys.items()}
    for node in graph:
        ident = node.get("spdxId") or node.get("@id") or ""
        if ident not in keys:
            view.ids.add(ident)
        if ident == view.root:
            _read_root(view, node, keys)
            continue
        if node.get("type") == "Annotation" and node.get("subject") == view.root:
            said = _statement(node)
            if said.get("kind") == FIELDS_KIND:
                _read_statement(view, said)
                continue
            if said.get("kind") == CONFLICT_KIND:
                held = view.conflicts.setdefault(conflict_field(said), [])
                held.extend(candidates_of(said))
                continue
        view.elements[keys.get(ident, ident)] = _dump(_renamed(node, keys))
    view.dependencies = _dependency_entries(graph, view.root)
    return view
