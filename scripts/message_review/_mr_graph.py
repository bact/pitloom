# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The checks every SBOM gets, whatever its scenario expects, beyond SPDX 3
(``_mr_spdx.py``). Each starts its key with ``rule-``.

- Each provenance statement follows the published schema of its marker.
- Each id an element names is one of the document, and each package, file,
  model, dataset and licence is reached: a relationship taken out leaves its
  target alone.
- The claims of an element are the same in its comment and in its record.
- Each claim has a basis and an asserter that its kind of source can have
  (``claims`` of ``pairs.yaml``), and a value that a conflict record says
  stands is one the claims name.

See also: ``_mr_rules.py`` (the lines against the records).
"""

from __future__ import annotations

import functools
import json
import re
from collections.abc import Iterator
from typing import Any

from _mr_check import Difference
from _mr_load import HERE
from _mr_read import Facts, claims_of
from jsonschema import Draft202012Validator

__all__ = ["names_outside", "on_disk", "on_graph"]

_SCHEMAS = (
    HERE.parents[1] / "working-docs" / "design" / "provenance-taxonomy" / "generated"
)
_REACHED = re.compile(r"(Package|File|LicenseExpression|LicensingText)$")
#: The start of one claim in a comment: its field, then its first key.
_CLAIM = re.compile(r"(?:^|; )([\w.\-/ ]+): (?=(?:[A-Z][A-Za-z\-]+): )")
_KEYS = ("Source", "Kind", "Asserter", "Basis")


@functools.lru_cache(maxsize=1)
def _validators() -> dict[str, Draft202012Validator]:
    """The validator of each marker (``.../fields/2``)."""
    made = {}
    for path in _SCHEMAS.glob("*.schema.json"):
        schema = json.loads(path.read_bytes())
        marker = str(schema.get("$id", "")).removesuffix("/schema.json")
        if marker:
            made[marker] = Draft202012Validator(schema)
    return made


def _statements(facts: Facts, merged: bool) -> Iterator[Difference]:
    for one in facts.elements.values():
        if one["type"] != "Annotation":
            continue
        try:
            said = json.loads(one.get("statement", ""))
        except ValueError:
            yield Difference("rule-statement", f"not JSON: {one.get('statement')}")
            continue
        marker = said.get("schema") if isinstance(said, dict) else None
        if merged and said.get("kind") == "fields":
            continue  # an input's own, copied as it is
        check = _validators().get(str(marker))
        if check is None:
            yield Difference("rule-statement", f"no schema of {marker}")
            continue
        for wrong in check.iter_errors(said):
            text = f"{str(marker).rsplit('/', 2)[-2]}: {wrong.json_path}"
            yield Difference("rule-schema", f"{text}: {wrong.message[:200]}")


def _named(element: dict[str, Any]) -> Iterator[str]:
    """Each id *element* names, its own left out."""
    held = [value for key, value in element.items() if key != "spdxId"]
    while held:
        value = held.pop()
        if isinstance(value, dict):
            held += value.values()
        elif isinstance(value, list):
            held += value
        elif isinstance(value, str):
            yield value


def _unresolved(facts: Facts, one: dict[str, Any]) -> Iterator[Difference]:
    """The ids that the element *one* names and the document does not hold."""
    inside = facts.document + "#"
    for target in sorted(set(_named(one))):
        an_id = target.startswith(inside) and " " not in target
        if an_id and target not in facts.elements:
            yield Difference("rule-unresolved", f"{one['type']} names {target}")
    if "subject" in one and one["subject"] not in facts.elements:
        yield Difference("rule-subject", f"a record is about {one['subject']}")
    if "from" not in one:
        return
    kind = one.get("relationshipType")
    if not one.get("to"):
        yield Difference("rule-unresolved", f"{kind} to none")
    if one["from"] not in facts.elements:
        yield Difference("rule-unresolved", f"{kind} from {one['from']}")


def _reached(facts: Facts, merged: bool) -> Iterator[Difference]:
    named: set[str] = set()
    for one in facts.elements.values():
        yield from _unresolved(facts, one)
        if one["type"] != "Annotation":
            named |= set(_named(one))
    for one in facts.elements.values():
        if _REACHED.search(one["type"]) and one["spdxId"] not in named and not merged:
            yield Difference("rule-alone", f"{one['type']} {one.get('name')}")


def _in_comment(comment: str) -> set[tuple[str, ...]]:
    """The claims the comment of an element states."""
    found: set[tuple[str, ...]] = set()
    for line in comment.splitlines():
        head, _, text = line.partition(": ")
        if head != "Metadata provenance/2":
            continue
        starts = [*_CLAIM.finditer(text)]
        ends = [one.start() for one in starts[1:]] + [len(text)]
        for start, end in zip(starts, ends, strict=True):
            parts = (one.split(": ", 1) for one in text[start.end() : end].split(" | "))
            said = {one[0]: one[1] for one in parts if len(one) == 2}
            if "Basis" in said:
                found.add((start[1], *(said.get(key, "") for key in _KEYS)))
    return found


def _of_no_dataset(facts: Facts, record: set[tuple[str, ...]]) -> Iterator[Difference]:
    """The ``dataset.<name>`` claims of *record* that are not the ``name`` in
    the comment of the dataset of that name."""
    stated = {
        (f"dataset.{one.get('name')}", *claim)
        for one in facts.elements.values()
        if one.get("type") == "dataset_DatasetPackage"
        for field, *claim in _in_comment(str(one.get("comment", "")))
        if field == "name"
    }
    for said in sorted(record - stated):
        yield Difference("rule-mirror", f"not of the dataset: {said}")


def _mirrored(facts: Facts) -> Iterator[Difference]:
    """The claims of each element's comment and record that are not in both. A
    ``dataset.<name>`` of a model's enrichment record is the ``name`` in that
    dataset's own comment."""
    for name, one in facts.elements.items():
        record = {
            (field, *(str(claim.get(key.lower()) or "") for key in _KEYS))
            for field, claim in claims_of(facts, name)
            if "basis" in claim
        }
        linked = {said for said in record if said[0].startswith("dataset.")}
        yield from _of_no_dataset(facts, linked)
        record -= linked
        comment = _in_comment(str(one.get("comment", "")))
        for said in sorted(record - comment):
            yield Difference("rule-mirror", f"in the record alone: {said}")
        for said in sorted(comment - record):
            yield Difference("rule-mirror", f"in the comment alone: {said}")


def _pairs(facts: Facts, known: dict[str, Any]) -> Iterator[Difference]:
    for one in facts.elements:
        for field, claim in claims_of(facts, one):
            if "basis" not in claim:
                continue
            kind = str(claim.get("kind", "none"))
            pair = [claim["basis"], claim.get("asserter")]
            pairs = known.get(kind, [])
            if pair not in pairs and [*pair, field] not in pairs:
                yield Difference("rule-claim", f"{field}: {kind} {pair}")


def _kept(facts: Facts) -> Iterator[Difference]:
    """A value that a record keeps is one that the claims of its subject
    name, from the same source."""
    keys = ("source", "basis", "asserter")
    for record in facts.conflicts:
        held = [
            claim
            for field, claim in claims_of(facts, record["subject"])
            if field == record.get("field")
        ]
        for one in record.get("candidate", []):
            if one.get("status") == "passed-over" or not held:
                continue
            if not any(
                all(one.get(key) == claim.get(key) for key in keys)
                and claim.get("value") in (None, one.get("value"))
                for claim in held
            ):
                text = (
                    f"{record.get('field')}: {[one.get(k) for k in ('value', *keys)]}"
                )
                yield Difference("rule-kept-claim", f"no such claim: {text}")


def _sha256(one: dict[str, Any]) -> list[str]:
    return [
        str(held["hashValue"])
        for held in one.get("verifiedUsing", [])
        if held.get("algorithm") == "sha256"
    ]


def on_disk(facts: Facts, disk: dict[str, str]) -> Iterator[Difference]:
    """The SHA-256 of each file and model against *disk*, the files the run
    was given."""
    for one in facts.elements.values():
        name, held = str(one.get("name")), _sha256(one)
        if one["type"] == "ai_AIPackage" and set(held) - set(disk.values()):
            yield Difference("rule-hash", f"{name}: no file given has its SHA-256")
        if (
            one["type"] != "software_File"
            or one.get("software_fileKind") == "directory"
        ):
            continue
        known = {
            digest
            for path, digest in disk.items()
            if f"/{path}".endswith(f"/{name}") or f"/{name}".endswith(f"/{path}")
        }
        if not known:
            yield Difference("rule-hash", f"{name}: no such file was given")
        elif not held or set(held) - known:
            text = "another SHA-256 than the file" if held else "no SHA-256"
            yield Difference("rule-hash", f"{name}: {text}")


def names_outside(one: Difference) -> bool:
    """Whether *one* says only that a record or a relationship of a bare
    fragment is about a package that another document holds."""
    if one.key == "rule-spdx":
        return "sh:class <https://spdx.org/rdf/3.0.1/terms/Core/Element>" in one.text
    if one.key == "rule-unresolved":
        return " from " in one.text
    return one.key in ("rule-subject", "rule-kept-claim")


def on_graph(facts: Facts, known: dict[str, Any], merged: bool) -> list[Difference]:
    """Every difference of one SBOM against the rules; *known* is ``claims``
    of ``pairs.yaml``, and *merged* whether it holds the input's own elements
    and records (``loom merge``)."""
    return [
        *_statements(facts, merged),
        *_reached(facts, merged),
        *([] if merged else _mirrored(facts)),
        *([] if merged else _pairs(facts, known)),
        *_kept(facts),
    ]
