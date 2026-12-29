# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the release sweep reads from one SBOM: a flat table of facts.

An element is told by its type and name, for a release may mint other ids,
and a reference by the element it points at. A fact is
``(part, subject, name) -> values``, the values a sorted list of texts:

- ``property``: a property of an element, a nested record by its key;
- ``relationship``: ``from``, type and ``to`` with its other properties;
- ``provenance``: an entry of a ``fields`` statement or a comment line, by
  its present field name (:data:`RENAMED`), its value the ``Source`` texts;
- ``conflict``: a conflict record, its value the candidates' values;
- ``statement``: a statement kind with its version;
- ``metadata``: an entry of the preserved metadata of a model;
- ``claim``, ``entry``: each key of an entry of a statement, in the form of
  today and of 0.25.2 (compared only where both sides use the same form);
- ``annotation``: a property of the Annotations but their statement, its
  values over all of them; ``context``: the ``@context`` of the document;
- ``unlisted``: the types of the elements a document or SBOM does not list;
- ``ids``: the id of an element; of the Annotations, their shapes;
- ``enrichment``: a field of the record of an enrichment run.

See also: ``_rs_diff.py`` (the compare).
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterator
from typing import Any, NamedTuple

__all__ = ["Fact", "Facts", "read_facts"]


class Fact(NamedTuple):
    """The key of a fact: its *part*, the *subject* (``type name``) and the
    *name* of what is said of it."""

    part: str
    subject: str
    name: str


Facts = dict[Fact, list[str]]

#: A provenance field of 0.25.2 -> its present name.
RENAMED = {
    "authors": "author",
    "originatedBy": "author",
    "originators": "author",
    "urls": "project_url",
    "dependencies": "dependency",
    "locked_dependencies": "locked_dependency",
    "download_location": "download_url",
    "software_attributionText": "attribution_text",
    "inputs": "input",
    "outputs": "output",
    "datasets": "dataset",
    "dataset_types": "dataset_type",
    "file_contributors": "file_contributor",
    "dependency_version": "version",
    "labels": "label",
    "archive_contents": "archive_content",
    "base_models": "base_model",
}
#: The part of a name before the dot, 0.25.2 -> present.
RENAMED_STEM = {"hyperparameters": "hyperparameter", "properties": "property"}
#: Keys of a model's preserved metadata, 0.25.2 -> present.
RENAMED_METADATA = {
    "labels": "label",
    "archive_contents": "archive_content",
    "lossName": "loss_name",
    "num_attributes": "attribute_count",
    "num_features": "feature_count",
    "valueTypes": "value_type",
    "truncatedKeyCount": "truncated_key_count",
    "truncatedKeys": "truncated_key",
}
_MAPS = ("fields", "field", "legacy", "stand_in")
_SKIPPED = frozenset({"creationInfo", "spdxId", "type", "@id"})
#: A version 4 UUID (of ``loom.bom()``, or an id registry made anew).
_RANDOM = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f-]{16}")
_LINE = re.compile(r"^Metadata provenance(?:/\d+)?: ")
_OLD_SCHEMA = "https://pitloom.dev/"
_OUTCOME_LINE = "Source outcome/"
_ENTRY = re.compile(r"(?:^|; )([^:;]+?): (?=[A-Z][A-Za-z -]*: )")
_SOURCE = re.compile(r"(?:^| \| )Source: (.*?)(?= \| [A-Z][A-Za-z-]*: |$)")
#: Keys that name the entry of a nested record, tried in turn.
_ENTRY_KEYS = ("algorithm", "key", "externalIdentifierType", "externalRefType")


def renamed(name: str, table: dict[str, str] | None = None) -> str:
    """*name* as the present release spells it."""
    names = RENAMED if table is None else table
    stem, dot, rest = name.partition(".")
    if dot and table is None and stem in RENAMED_STEM:
        return f"{RENAMED_STEM[stem]}.{names.get(rest, rest)}"
    return names.get(name, name) if not dot else f"{names.get(stem, stem)}.{rest}"


def _text(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def _sources(entry: Any) -> list[str]:
    """The ``source`` texts of a statement entry, of any release."""
    if isinstance(entry, list):
        return sorted({text for one in entry for text in _sources(one)})
    if isinstance(entry, dict):
        if (said := entry.get("source")) is None:
            return ["(no source)"]
        inside = f" in {box}" if (box := entry.get("container")) else ""
        agree = _sources(entry.get("agrees") or [])
        return sorted({f"{said}{inside}", *agree})
    return [str(entry)]


class _Reader:
    """One graph: its elements by id, each with the text that names it."""

    def __init__(self, graph: list[dict[str, Any]]) -> None:
        self._old = False  # what is read now is in the form of 0.25.2
        self.facts: defaultdict[Fact, list[str]] = defaultdict(list)
        self.names: dict[str, str] = {}
        held: Counter[str] = Counter()
        self.nodes = [n for n in graph if isinstance(n, dict)]
        for node in self.nodes:
            ident = node.get("spdxId") or node.get("@id")
            if not isinstance(ident, str) or node.get("type") in (
                "Annotation",
                "Relationship",
            ):
                continue
            named = self._named(node)
            held[named] += 1
            self.names[ident] = named if held[named] == 1 else f"{named} #{held[named]}"

    @staticmethod
    def _named(node: dict[str, Any]) -> str:
        kind = str(node.get("type", "?")).rsplit("_", 1)[-1]
        if kind in ("SpdxDocument", "Sbom"):
            return kind
        for key in ("name", "simplelicensing_licenseExpression"):
            if isinstance(node.get(key), str):
                return f"{kind} {node[key]}"
        return kind

    def refer(self, value: str) -> str:
        """*value*, or the name of the element it is the id of."""
        return f"<{self.names[value]}>" if value in self.names else value

    def _flat(self, prop: str, value: Any) -> Iterator[tuple[str, str]]:
        if isinstance(value, list):
            for one in value:
                yield from self._flat(prop, one)
        elif isinstance(value, dict):
            named = next((value[k] for k in _ENTRY_KEYS if k in value), None)
            rest = {
                k: self.refer(v) if isinstance(v, str) else v
                for k, v in value.items()
                if k not in _ENTRY_KEYS and k not in _SKIPPED
            }
            said = _text([*rest.values()][0] if len(rest) == 1 else rest)
            full = f"{prop}[{named}]" if named is not None else prop
            yield full, said
            yield f"{full}:type", str(value.get("type"))
        else:
            yield prop, self.refer(value) if isinstance(value, str) else _text(value)

    def read(self) -> Facts:
        """Every fact of the graph."""
        self._unlisted()
        for node in self.nodes:
            kind = node.get("type")
            if kind == "Annotation":
                self._annotation(node)
            elif isinstance(kind, str) and kind.endswith("Relationship"):
                self._relationship(node)
            else:
                self._element(node)
        # A relationship or a value stated twice is another fact than once.
        counted = ("property", "relationship", "unlisted")
        return {
            key: sorted(values if key.part in counted else set(values))
            for key, values in self.facts.items()
        }

    def _unlisted(self) -> None:
        """The types of the elements a document or SBOM does not list."""
        for whole in self.nodes:
            if isinstance(whole.get("element"), list):
                kind = self._named(whole)
                listed = {one for one in whole["element"] if isinstance(one, str)}
                for node in self.nodes:
                    ident = node.get("spdxId")
                    if ident not in listed and ident != whole.get("spdxId") and ident:
                        fact = Fact("unlisted", kind, "")
                        self.facts[fact].append(str(node.get("type")))

    def _element(self, node: dict[str, Any]) -> None:
        subject = self.names.get(str(node.get("spdxId") or node.get("@id")), "?")
        if node.get("type") == "CreationInfo":
            subject = "CreationInfo"
        self.facts[Fact("element", subject, "")].append("")
        ident = _RANDOM.sub("<random>", str(node.get("spdxId")))
        self.facts[Fact("ids", subject, "")].append(ident)
        for prop, value in node.items():
            if prop == "comment":
                self._comment(subject, str(value))
            elif prop not in _SKIPPED and prop != "element":
                for name, said in self._flat(prop, value):
                    self.facts[Fact("property", subject, name)].append(said)

    def _comment(self, subject: str, comment: str) -> None:
        for line in comment.split("\n"):
            found = _LINE.match(line)
            if line.startswith(_OUTCOME_LINE):
                self.facts[Fact("outcome", subject, "")].append(line)
            elif not found:
                self.facts[Fact("property", subject, "comment")].append(line)
            else:
                self._old = "/" not in found[0]
                self._line(subject, line[found.end() :])

    def _line(self, subject: str, body: str) -> None:
        starts = list(_ENTRY.finditer(body))
        if before := body[: starts[0].start() if starts else None]:
            self.facts[Fact("property", subject, "comment")].append(before)
        for at, match in enumerate(starts):
            end = starts[at + 1].start() if at + 1 < len(starts) else None
            entry = body[match.end() : end]
            said = _SOURCE.findall(entry) or [entry]
            fact = Fact("comment-line", subject, self._name(match.group(1)))
            self.facts[fact].extend(said)

    def _relationship(self, node: dict[str, Any]) -> None:
        kind = str(node.get("relationshipType"))
        start = self.refer(str(node.get("from")))
        rest = {
            k: v
            for k, v in node.items()
            if k not in _SKIPPED and k not in ("from", "to", "relationshipType")
        }
        ends = node.get("to") or ["(none)"]
        for end in [ends] if isinstance(ends, str) else ends:
            end = self.refer(_text(end))
            subject = f"{start} {kind} {end}"
            self.facts[Fact("relationship", subject, "")].append(str(node["type"]))
            for prop, value in rest.items():
                if prop == "comment":
                    self._comment(subject, str(value))
                    continue
                for name, said in self._flat(prop, value):
                    self.facts[Fact("property", subject, name)].append(said)
        self.names.setdefault(str(node.get("spdxId")), f"{start} {kind}")

    def _annotation(self, node: dict[str, Any]) -> None:
        ident = str(node.get("spdxId")).rsplit("#", 1)[-1]
        shape = re.sub(r"(?<=-)[0-9a-f]+$", "<n>", ident)
        self.facts[Fact("ids", "Annotation", "")].append(shape)
        for prop in node.keys() - _SKIPPED - {"subject", "statement"}:
            self.facts[Fact("annotation", "", prop)].append(_text(node[prop]))
        subject = self.names.get(str(node.get("subject")))
        if subject is None:
            found = next(
                (n for n in self.nodes if n.get("spdxId") == node.get("subject")), {}
            )
            ends = found.get("to") or ["?"]
            subject = " ".join(
                (
                    self.refer(str(found.get("from"))),
                    str(found.get("relationshipType")),
                    self.refer(_text(ends[0])),
                )
            )
        try:
            said = json.loads(node.get("statement", ""))
        except (TypeError, ValueError):
            said = None
        if not isinstance(said, dict) or "kind" not in said:
            text = str(node.get("statement"))
            self.facts[Fact("property", subject, "annotation")].append(text)
            return
        self._old = str(said.get("schema")).startswith(_OLD_SCHEMA)
        schema = str(said.get("schema", "")).rsplit("/", 1)[-1]
        fact = Fact("statement", subject, str(said["kind"]))
        form = "0.25.2" if self._old else "new"
        self.facts[fact].append(f"{form} {said['kind']}/{schema}")
        getattr(self, f"_say_{said['kind'].replace('-', '_')}", self._say_rest)(
            subject, said
        )

    def _say_rest(self, subject: str, said: dict[str, Any]) -> None:
        for key in said:
            if key not in ("kind", "schema"):
                fact = Fact("statement-key", subject, f"{said['kind']}.{key}")
                self.facts[fact].append(_RANDOM.sub("<random>", _text(said[key])))

    def _name(self, name: str, table: dict[str, str] | None = None) -> str:
        """*name* as the present release spells it, where a statement or a line
        of the form of 0.25.2 says it."""
        return renamed(name, table) if self._old else name

    def _detail(self, form: str, subject: str, field: str, entry: Any) -> None:
        """Every key of *entry*, of the form *form* (``claim``, ``entry``)."""
        for one in entry if isinstance(entry, list) else [entry]:
            for key, value in one.items() if isinstance(one, dict) else ():
                fact = Fact(form, subject, f"{field}:{key}")
                self.facts[fact].append(_RANDOM.sub("<random>", _text(value)))

    def _say_fields(self, subject: str, said: dict[str, Any]) -> None:
        for name in _MAPS:
            entries = said.get(name)
            for field, entry in entries.items() if isinstance(entries, dict) else ():
                part = "stand-in" if name == "stand_in" else "provenance"
                field = self._name(field)
                self.facts[Fact(part, subject, field)].extend(_sources(entry))
                form = "claim" if name in ("field", "stand_in") else "entry"
                self._detail(form, subject, field, entry)
        for one in said.get("source_outcome") or ():
            self.facts[Fact("outcome", subject, "")].append(_text(one))

    def _say_conflict(self, subject: str, said: dict[str, Any]) -> None:
        held = said.get("candidates") or said.get("candidate") or []
        field = self._name(str(said.get("field")))
        fact = Fact("conflict", subject, field)
        if "candidate" in said:
            self._detail("claim", subject, f"conflict {field}", held)
        for one in held:
            self.facts[fact].append(_text(one.get("value")))

    def _say_enrichment(self, subject: str, said: dict[str, Any]) -> None:
        for one in said.get("changes") or ():
            name = self._name(str(one.get("field")).split(":", 1)[0])
            fact = Fact("enrichment", subject, name)
            self.facts[fact].append(_text(one.get("after")))
        for field, entry in (said.get("field") or {}).items():
            fact = Fact("enrichment", subject, field.split(".", 1)[0])
            for one in entry if isinstance(entry, list) else [entry]:
                self.facts[fact].append(_text(one.get("value")))

    def _say_artifact_metadata(self, subject: str, said: dict[str, Any]) -> None:
        for name, value in said.items():
            if name in ("kind", "schema"):
                continue
            name = self._name(name, RENAMED_METADATA)
            for key, one in value.items() if isinstance(value, dict) else [("", value)]:
                key = self._name(key, RENAMED_METADATA)
                fact = Fact("metadata", subject, f"{name}.{key}".rstrip("."))
                self.facts[fact].append(_text(one))


def read_facts(sbom: bytes | None) -> Facts:
    """The facts of the SBOM *sbom*; none of one that is absent or is no
    SPDX 3 JSON-LD graph."""
    try:
        loaded = json.loads(sbom or b"")
    except ValueError:
        return {}
    graph = loaded.get("@graph") if isinstance(loaded, dict) else None
    if not isinstance(graph, list):
        return {}
    facts = _Reader(graph).read()
    facts[Fact("context", "", "")] = [_text(loaded.get("@context"))]
    return facts
