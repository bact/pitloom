# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The classes of the project-metadata sweep (``--project``) and the
rules they rest on: which fields a ruling dropped, today's key of a
project field and its claim key, which claims are transparent (ruling
R-2s), the stand-in marks.

See also: ``_cs_project_classify.py`` (the compare),
``working-docs/implementation/project-metadata-sweep.md``.
"""

from __future__ import annotations

import json
import re
from typing import Any, NamedTuple

from _cs_conflict_form import KEPT_RULE
from _cs_project_records import CLAIMS_MAP, CONFLICT_KIND, FIELDS_KIND
from _cs_segments import segments

__all__ = [
    "CLASSES",
    "UNEXPLAINED",
    "Finding",
    "claim_of_text",
    "container_only",
    "source_only",
    "transparent",
]

CLAIM_FORM = "claim-form"
DROPPED = "dropped-by-ruling"
STAND_IN = "stand-in-mark"
VERSION_GONE = "version-unknown-gone"
SHORT_FORM = "comment-short-form"
CONFLICT_SOURCE = "conflict-source-claim-form"
#: A ``conflict/1`` record as ``conflict/2``; its rule on the kept entry.
CONFLICT_RECORD = "conflict-record-2"
CONFLICT_RULE = "conflict-rule"
#: The record of a package a lock pins at several versions.
LOCKED_VERSIONS = "locked-versions-record"
ADDED = "entry-added"
RENUMBERED = "annotation-renumbered"
FILLED = "filled-from-manifest"
CONTAINER = "archive-container-canonical"
UNEXPLAINED = "UNEXPLAINED"
CLASSES = (
    UNEXPLAINED,
    CLAIM_FORM,
    DROPPED,
    STAND_IN,
    VERSION_GONE,
    SHORT_FORM,
    CONFLICT_SOURCE,
    CONFLICT_RECORD,
    CONFLICT_RULE,
    LOCKED_VERSIONS,
    ADDED,
    FILLED,
    CONTAINER,
    RENUMBERED,
)
#: Fields whose entry ruling Q8 (point 2) drops: the SBOM holds no value.
DROPPED_FIELDS = ("readme", "keywords", "requires_python")
#: Today's key of a project field -> its claim key (``urls``: a prefix).
CLAIM_KEYS = {
    "name": "name",
    "version": "version",
    "description": "description",
    "authors": "author",
    "urls": "project_url.",
}
#: The properties that hold each field's value.
VALUE_PROPS = {
    "name": ("name",),
    "version": ("software_packageVersion",),
    "description": ("description",),
    "authors": ("originatedBy",),
    "urls": ("software_homePage", "software_downloadLocation"),
}
TECHNIQUE = "Technique: "
STAND_IN_TEXT = f"{TECHNIQUE}stand-in-"
#: The stand-in techniques each field may carry: the environment root's
#: name, version and description; a package named ``unknown``.
STAND_IN_MARKS = {
    "name": ("stand-in-root", "stand-in-name"),
    "version": ("stand-in-root",),
    "description": ("stand-in-root",),
}
_TRANSPARENT_KINDS = ("manifest", "build-backend")
#: The facets of a claim that say how its value was got or changed.
_HOW = ("method", "technique", "change", "superseded")


class Finding(NamedTuple):
    """One classified difference of the run *run* (``<case>/<config>``)."""

    cls: str
    run: str
    field: str
    detail: str
    base: str
    head: str


def as_text(value: Any) -> str:
    if value is None:
        return "-"
    return value if isinstance(value, str) else json.dumps(value, sort_keys=True)


def claim_keys(statement: dict[tuple[str, str], Any], key: str) -> list[str]:
    """The claim keys of *statement* that are *key* (a prefix ending in
    ``.`` takes every key under it), sorted."""
    return sorted(
        fld
        for name, fld in statement
        if name == CLAIMS_MAP
        and (fld == key or (key.endswith(".") and fld.startswith(key)))
    )


def claims_of(statement: dict[tuple[str, str], Any], key: str) -> list[Any]:
    """The claim records of the claim key *key* (:func:`_claim_keys`)."""
    out: list[Any] = []
    for fld in claim_keys(statement, key):
        value = statement[(CLAIMS_MAP, fld)]
        out.extend(value if isinstance(value, list) else [value])
    return out


def field_of(claim_key: str) -> str:
    """Today's field of the claim key *claim_key* (itself if none)."""
    for fld, key in CLAIM_KEYS.items():
        if claim_key == key or (key.endswith(".") and claim_key.startswith(key)):
            return fld
    return claim_key


def claim_of_text(text: str) -> dict[str, Any]:
    """The claim record of the claim string *text* (``Source: x | Kind: y
    | ...``): each part's label, lower case, -> its text read back."""
    out: dict[str, Any] = {}
    for label, sep, value in segments(text):
        out[label.strip().lower() if sep else ""] = value if sep else label
    return out


def transparent(claim: Any, kinds: tuple[str, ...] = _TRANSPARENT_KINDS) -> bool:
    """Whether *claim* is a transparent-manifest claim: a manifest or
    build-backend file (a source of one of *kinds*) the originator
    declares, read with no method or technique, change or superseded
    value, not from the ``classifiers`` (the claims the ``minimal`` rule
    drops; a field stays while one of its claims is not transparent), and
    not one kept by a rule over another source's."""
    if not isinstance(claim, dict):
        return False
    return (
        claim.get("kind") in kinds
        and claim.get("asserter") == "originator"
        and claim.get("basis") == "declared"
        and not any(key in claim for key in _HOW)
        and claim.get("rule") != KEPT_RULE
        and "classifiers" not in json.dumps(claim.get("location", ""))
    )


def is_dropped_key(fld: str) -> bool:
    return fld in DROPPED_FIELDS or fld.replace("-", "_") in DROPPED_FIELDS


def cause(key: str) -> str:
    """The class that adds or drops the main package's Annotation *key*
    (its fields statement: an entry added or dropped; a conflict record:
    dropped by ruling); ``""`` for any other."""
    if f"|{FIELDS_KIND}|" in key:
        return f"{ADDED} or {DROPPED}"
    if f"|{CONFLICT_KIND}|" in key:
        return DROPPED
    return ""


def source_only(left: Any, right: Any) -> bool:
    """Whether two conflict candidate lists differ only in their sources,
    the head's each a claim string."""
    if not (isinstance(left, list) and isinstance(right, list)):
        return False
    if len(left) != len(right):
        return False
    for one, two in zip(left, right, strict=True):
        if not (isinstance(one, dict) and isinstance(two, dict)):
            return False
        rest = {k: v for k, v in one.items() if k != "source"}
        if rest != {k: v for k, v in two.items() if k != "source"}:
            return False
        source = str(two.get("source", ""))
        if not (source.startswith("Source: ") and " | Kind: " in source):
            return False
    return True


#: An archive's ``File:``/``Container:`` value: a given or canonical file
#: name, or the kind word where the archive's metadata gives no name; in a
#: provenance string or as a statement's JSON key (escaped or not).
_ARCHIVE_NAME = re.compile(
    r"(\b(?:File|Container): |\\*\"(?:file|container)\\*\"\s*:\s*\\*\")"
    r"(?:wheel|sdist|[^|;\n\"\\]*?\.(?:whl|tar\.gz|zip))(?=$|[ |;\n\"\\])"
)


def container_only(left: Any, right: Any) -> bool:
    """Whether *left* and *right* differ only in an archive's container
    name (the head names it by the name its metadata gives)."""
    one, two = as_text(left), as_text(right)
    if one == two:
        return False
    return _ARCHIVE_NAME.sub(r"\1#", one) == _ARCHIVE_NAME.sub(r"\1#", two)
