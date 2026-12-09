# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What one run of an outcome case left, as flat records to compare
between two trees: the run record's settings, every source outcome, every
provenance entry, every ``stderr`` line by its code, the exit status and
a digest of the rest of the SBOM.

A record is a key and a text. The keys: ``exit``; ``sbom`` (``yes`` or
``no``); ``setting/<name>``; ``outcome/<form>/<element type>/<source>``;
``entry/<form>/<element type>/<key>#<index>``; ``line/<level>: <text>``
(the text without its code, the code the record's text, so a line whose
code alone changed is one record changed); ``rest`` (the SHA-256 of the
graph without its provenance: every other byte Pitloom wrote).

See also: ``_cs_entries.py`` (the entries), ``_cs_facts.py`` (the outcome
lines of a comment), ``_cs_outcome_classes.py`` (what a difference is).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from typing import Any

import _cs_constants as k
from _cs_entries import entries_of
from _cs_facts import comment_outcomes

__all__ = ["RUN_KIND", "outcome_source", "records", "stderr_records"]

#: The ``kind`` of a run record's statement.
RUN_KIND = "run"
#: A coded line of stderr: its level, its text and its code.
_CODED = re.compile(r"(INFO|WARNING|ERROR): (.*) \[([a-z0-9/-]+)\]")
_LEVELLED = re.compile(r"(INFO|WARNING|ERROR): (.*)")
#: The lines of an element's comment that are provenance.
_PROVENANCE_LINE = re.compile(r"(Metadata provenance|Source outcome)(/[0-9]+)?: ")


def outcome_source(text: str) -> str:
    """The source an outcome string *text* names: its first segment."""
    return text.split(" | ", 1)[0].removeprefix("Source: ")


def stderr_records(text: str, masks: Iterable[tuple[str, str]]) -> dict[str, str]:
    """One record per line of stderr *text* that has a level, each of
    *masks* (a path of this run, what stands for it) replaced first; a
    line said twice is one record, its codes joined."""
    found: dict[str, list[str]] = {}
    for raw in text.splitlines():
        line = raw
        for path, name in masks:
            line = line.replace(path, name)
        coded = _CODED.fullmatch(line)
        plain = coded or _LEVELLED.fullmatch(line)
        if plain is None:
            continue  # a traceback's line: the exit status tells
        code = coded.group(3) if coded else ""
        found.setdefault(f"line/{plain.group(1)}: {plain.group(2)}", []).append(code)
    return {key: ",".join(codes) for key, codes in found.items()}


def _statement(item: Any) -> dict[str, Any]:
    """The statement of the Annotation *item* as an object, else ``{}``."""
    if not isinstance(item, dict) or item.get("type") != "Annotation":
        return {}
    try:
        parsed = json.loads(item.get("statement", ""))
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _is_provenance(item: Any) -> bool:
    return _statement(item).get("kind") in (k.FIELDS_KIND, RUN_KIND)


def _without_provenance(item: Any) -> Any:
    """*item* with the provenance lines of its comment left out."""
    if not isinstance(item, dict) or not isinstance(item.get("comment"), str):
        return item
    kept = [
        line for line in item["comment"].split("\n") if not _PROVENANCE_LINE.match(line)
    ]
    return {**item, "comment": "\n".join(kept)}


def _rest(graph: list[Any]) -> str:
    kept = [_without_provenance(item) for item in graph if not _is_provenance(item)]
    text = json.dumps(kept, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _outcome_records(graph: list[Any]) -> dict[str, str]:
    types = {
        item["spdxId"]: str(item.get("type"))
        for item in graph
        if isinstance(item, dict) and isinstance(item.get("spdxId"), str)
    }
    found: dict[str, str] = {}
    for item in graph:
        statement = _statement(item)
        listed = statement.get(k.OUTCOME_KEY, [])
        if statement.get("kind") == k.FIELDS_KIND and isinstance(listed, list):
            kind = types.get(str(item.get("subject")), "")
            for text in listed:
                found[f"outcome/statement/{kind}/{outcome_source(str(text))}"] = text
        if isinstance(item, dict):
            for text in comment_outcomes(item.get("comment")):
                kind = str(item.get("type"))
                found[f"outcome/comment/{kind}/{outcome_source(text)}"] = text
    return found


def records(sbom: bytes | None, exit_code: int | None) -> dict[str, str]:
    """The records of one run but its stderr's: *sbom* as written (``None``:
    none was) and its *exit_code* (``None``: it did not end)."""
    found = {"exit": str(exit_code), "sbom": "no" if sbom is None else "yes"}
    if sbom is None:
        return found
    document = json.loads(sbom)
    graph: list[Any] = document["@graph"]
    for item in graph:
        statement = _statement(item)
        settings = statement.get("setting")
        if statement.get("kind") == RUN_KIND and isinstance(settings, dict):
            for name, value in settings.items():
                found[f"setting/{name}"] = str(value)
    found.update(_outcome_records(graph))
    for entry in entries_of("", document):
        key = f"entry/{entry.form}/{entry.type}/{entry.key}#{entry.index}"
        found[key] = entry.text
    found["rest"] = _rest(graph)
    return found
