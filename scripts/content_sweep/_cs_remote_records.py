# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the remote-route sweep reads from one run (``--remote``).

Every fact of a run as one flat record, ``(element, part, key) -> text``,
so that two trees compare key by key and nothing is left unread:

- an element is named by its type and name (``ai_AIPackage sweep/full``),
  by its type and the fragment of its id where it has no name, and the
  run record by ``run``;
- of an Annotation's statement: each entry of each map
  (``statement.field``, ``statement.legacy``; the artifact-metadata
  statement under ``metadata.<map>``; the run record under
  ``run.<map>``), each item of a list (``source_outcome``), any other
  value under its own key;
- of an element's comment: each entry of the two provenance lines
  (``comment.v1``, ``comment.v2``) and every other line
  (``comment.line``);
- every other property (``prop``), an Annotation's id left out: its
  number moves when another Annotation is added;
- the lines of stdout and stderr (``line``, a repeat numbered) and the
  exit status, under the elements ``stdout``, ``stderr`` and ``exit``.

See also: ``_cs_project_records.py`` (the comment lines, reused),
``_cs_remote_classify.py`` (the compare).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any

from _cs_diff import RunFiles
from _cs_facts import usable_sbom
from _cs_project_records import comment_entries
from _cs_remote_conflict import CONFLICT_PART

__all__ = ["Key", "document_records", "run_records"]

#: ``(element, part, key)``.
Key = tuple[str, str, str]
RUN = "run"
#: The id of a numbered Annotation: of its kind, or (0.25.2) of none.
_ANNOTATION_ID = re.compile(r"#(?:Annotation(?:-[a-z]+)*|RunRecord)-\d+$")
_SKIPPED = ("creationInfo", "spdxId", "@id", "comment", "statement", "subject")
#: The statement kinds read under a part name of their own.
_PARTS = {"fields": "statement", "artifact-metadata": "metadata", "run": RUN}
_COMMENT_PARTS = {"v1": "comment.v1", "v2": "comment.v2"}


def _dump(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, sort_keys=True, ensure_ascii=True)


def _ident(node: dict[str, Any]) -> str:
    return str(node.get("spdxId") or node.get("@id") or "")


def _names(graph: list[dict[str, Any]]) -> dict[str, str]:
    """An element's id -> its name here: type and name, the fragment of
    its id added when two share both, or type and fragment with no name."""
    shared = Counter(
        (n.get("type"), n.get("name")) for n in graph if isinstance(n.get("name"), str)
    )
    names = {}
    for node in graph:
        ident, kind, name = _ident(node), node.get("type", ""), node.get("name")
        fragment = ident.rsplit("#", 1)[-1]
        if isinstance(name, str) and shared[(kind, name)] == 1:
            names[ident] = f"{kind} {name}"
        elif isinstance(name, str):
            names[ident] = f"{kind} {name} ({fragment})"
        else:
            names[ident] = f"{kind} {fragment}"
    return names


def _renamed(value: Any, names: dict[str, str]) -> Any:
    """*value* with each Annotation's id replaced by a fixed word."""
    if isinstance(value, str):
        return "<annotation>" if _ANNOTATION_ID.search(value) else value
    if isinstance(value, list):
        return [_renamed(item, names) for item in value]
    if isinstance(value, dict):
        return {key: _renamed(item, names) for key, item in value.items()}
    return value


def _statement(text: Any) -> Any:
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def _add(out: dict[Key, str], key: Key, value: Any) -> None:
    """Record *value* under *key*; a key met again gets a number."""
    final, count = key, 1
    while final in out:
        count += 1
        final = (key[0], key[1], f"{key[2]} #{count}")
    out[final] = _dump(value)


def _statement_records(out: dict[Key, str], subject: str, said: Any) -> None:
    if not isinstance(said, dict):
        _add(out, (subject, "statement.text", ""), said)
        return
    if said.get("kind") == "conflict":
        _add(out, (subject, CONFLICT_PART, str(said.get("field"))), said)
        return
    part = _PARTS.get(str(said.get("kind")), f"statement.{said.get('kind')}")
    element = RUN if part == RUN else subject
    for name, entries in sorted(said.items()):
        if isinstance(entries, dict):
            for key, entry in sorted(entries.items()):
                _add(out, (element, f"{part}.{name}", key), entry)
        elif isinstance(entries, list):
            for item in entries:
                _add(out, (element, f"{part}.{name}", _dump(item)), "present")
        else:
            _add(out, (element, part, name), entries)


def _comment_records(out: dict[Key, str], element: str, comment: str) -> None:
    for (line, fld), texts in sorted(comment_entries(comment).items()):
        part = _COMMENT_PARTS.get(line)
        for text in texts:
            if part is None:
                _add(out, (element, "comment.line", text), "present")
            else:
                _add(out, (element, part, fld), text)


def document_records(document: dict[str, Any]) -> dict[Key, str]:
    """The records of the SBOM *document* (a loaded JSON-LD)."""
    graph = [n for n in document.get("@graph", []) if isinstance(n, dict)]
    names = _names(graph)
    out: dict[Key, str] = {}
    for node in graph:
        if node.get("type") == "Annotation":
            subject = names.get(str(node.get("subject")), str(node.get("subject")))
            _statement_records(out, subject, _statement(node.get("statement")))
            element = f"Annotation of {subject}"
        else:
            element = names[_ident(node)]
            _add(out, (element, "element", ""), "present")
            if isinstance(node.get("comment"), str):
                _comment_records(out, element, node["comment"])
        for key, value in sorted(node.items()):
            if key not in _SKIPPED or (key == "comment" and not isinstance(value, str)):
                _add(out, (element, "prop", key), _renamed(value, names))
    return out


def _line_records(out: dict[Key, str], stream: str, raw: bytes) -> None:
    for line in raw.decode("utf-8", "replace").splitlines():
        _add(out, (stream, "line", line), "present")


def run_records(files: RunFiles) -> dict[Key, str]:
    """The records of one run: its SBOM's (none without a usable one), its
    output lines and its exit status."""
    document = usable_sbom(files.sbom)
    out = document_records(document) if document is not None else {}
    out[("sbom", "written", "")] = "yes" if document is not None else "no"
    _line_records(out, "stdout", files.stdout)
    _line_records(out, "stderr", files.stderr)
    out[("exit", "status", "")] = str(files.exit_code)
    return out
