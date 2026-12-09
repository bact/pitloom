# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The classes of the dependency sweep (``--dependencies``) and the rules
they rest on: today's key of a field and its claim key, which entry was
dropped by a ruling, when a claim states the fact of today's entry.

Pure: reads the JSON of the two SBOMs only, never the Pitloom it tests.

See also: ``_cs_deps_classify.py`` (the compare),
``working-docs/implementation/dependencies-sweep.md``.
"""

from __future__ import annotations

import json
from typing import Any, NamedTuple

__all__ = [
    "CLASSES",
    "UNEXPLAINED",
    "Finding",
    "entry_claims",
    "package_split",
    "renamed",
    "same_fact",
    "transparent",
]

CLAIM_FORM = "claim-form"
DROPPED = "dropped-by-ruling"
RENAMED = "renamed-kept-form"
RENAMED_SINGULAR = "renamed-singular"
PACKAGE_SPLIT = "package-split"
VERSION_GONE = "version-unknown-gone"
VERSION_ADDED = "version-claim-added"
ADDED = "entry-added"
OUTCOME = "outcome-added"
#: A bundled library's ``package`` note -> its ``name``, its
#: ``primary_purpose`` (``library-file-suffix``) and, in a vendoring
#: directory only, its ``dependency`` (R-a, ruled 2026-12-09, owner's words
#: "A: primary_purpose").
LIBRARY_PURPOSE = "library-purpose-claim"
SHORT_FORM = "comment-short-form"
CONFLICT_SOURCE = "conflict-source-claim-form"
UNEXPLAINED = "UNEXPLAINED"
CLASSES = (
    UNEXPLAINED,
    CLAIM_FORM,
    DROPPED,
    RENAMED,
    RENAMED_SINGULAR,
    PACKAGE_SPLIT,
    VERSION_GONE,
    VERSION_ADDED,
    ADDED,
    OUTCOME,
    LIBRARY_PURPOSE,
    SHORT_FORM,
    CONFLICT_SOURCE,
)
#: Today's entries no element holds the value of (ruled 2026-12-08: an
#: entry is about a value the SBOM holds).
DROPPED_FIELDS = ("declared_constraint",)
#: Today's key -> the claim form's.
RENAMES = {
    "originatedBy": "author",
    "software_attributionText": "attribution_text",
    "locked_dependencies": "locked_dependency",
    "dependencies": "dependency",
}
#: The renames that only make a key singular (ruled 2026-12-09).
SINGULAR = frozenset({"locked_dependencies", "dependencies"})
#: Today's ``package`` entry -> the claim fields that stand for it, by its
#: text: pipdeptree's package (its name and version), a bundled library
#: (its name, purpose and, found in a vendoring tool's directory only, edge).
PHANTOM_NOTE = "Phantom dependency bundled in distribution artifact"
PACKAGE_PARTS = {
    "pipdeptree (deployed environment)": {
        "name": ("pipdeptree", (None,)),
        "version": ("pipdeptree", ("environment-inspection",)),
        "dependency": ("pipdeptree", (None, "installed-requirement-match")),
    },
    PHANTOM_NOTE: {
        "name": (None, ("file-name-stem",)),
        "primary_purpose": (None, ("library-file-suffix",)),
        "dependency": (None, ("bundled-library",)),
    },
}
#: The parts a ``package`` entry may stand for without: an edge only in a
#: vendoring directory (R-a).
OPTIONAL_PARTS = frozenset({(PHANTOM_NOTE, "dependency")})
ENVIRONMENT_VERSION_NOTE = (
    "Version resolved: Build-time environment (importlib.metadata)"
)
#: Today's ``Method`` word -> what the claim says instead.
METHOD_FACETS: dict[str, dict[str, str]] = {
    "resolved_lockfile": {"kind": "lock-file"},
    "pinned_requirements": {"kind": "pin-file"},
    "parsed_author_list": {"method": "parsed", "technique": "list-split"},
}
LOCK_VERSION_NOTE = "Version resolved: Project lock file"
_ARCHIVE_LABELS = {"sdist PKG-INFO": "PKG-INFO", "wheel METADATA": "METADATA"}
_FOLDERS = (".egg-info", ".dist-info")
_TRANSPARENT_KINDS = ("manifest", "build-backend")
_HOW = ("method", "technique", "change", "superseded", "rule")


class Finding(NamedTuple):
    """One classified difference of the run *run* (``<case>/<config>``)."""

    cls: str
    run: str
    field: str
    detail: str
    base: str
    head: str


def renamed(field: str) -> str:
    """The claim form's key of today's key *field*."""
    return RENAMES.get(field, field)


def text_entry(text: str) -> dict[str, Any]:
    """The entry of a comment line's text, ``Key: value | ...`` (keys lower
    case); text with no key is a note."""
    out: dict[str, Any] = {}
    for part in text.split(" | "):
        key, sep, value = part.partition(": ")
        if sep and key[:1].isupper() and " " not in key.strip():
            out[key.strip().lower()] = value
        else:
            out["note"] = f"{out['note']} | {part}" if "note" in out else part
    return out


def entry_claims(value: str) -> list[dict[str, Any]]:
    """The records of an entry: a statement's JSON (one record or a list),
    else a comment text; never empty."""
    try:
        loaded = json.loads(value)
    except ValueError:
        return [text_entry(value)]
    if isinstance(loaded, list):
        return [c for c in loaded if isinstance(c, dict)] or [{}]
    return [loaded] if isinstance(loaded, dict) else [{"note": str(loaded)}]


def is_claim(record: dict[str, Any]) -> bool:
    """Whether *record* is in the claim form (it names who asserts it)."""
    return "asserter" in record


def _label_ok(base: dict[str, Any], claim: dict[str, Any]) -> bool:
    label = str(base.get("source", ""))
    if label in _ARCHIVE_LABELS:
        return claim.get("source") == _ARCHIVE_LABELS[label] and claim.get(
            "container"
        ) == base.get("file")
    if label.endswith(_FOLDERS) and "file" in base:
        return claim.get("source") == base["file"] and claim.get("container") == label
    if ", " in label:
        return claim.get("source") in label.split(", ")
    return claim.get("source") == label


def _version_ok(base: dict[str, Any], claim: dict[str, Any], package: str) -> bool:
    """A version note of a lock against the lock's claim of the record: a
    lock file's at its ``version`` key, a pin file's at none; the
    environment's note against the claim of its inspection."""
    if base.get("note") == ENVIRONMENT_VERSION_NOTE:
        return (
            claim.get("source") == "installed metadata"
            and claim.get("technique") == "environment-inspection"
            and claim.get("package") == package
        )
    where = {"lock-file": "version", "pin-file": None}
    kind = claim.get("kind")
    return (
        base.get("note") == LOCK_VERSION_NOTE
        and kind in where
        and claim.get("location") == where[str(kind)]
        and claim.get("package") == package
    )


def same_fact(base: dict[str, Any], claims: list[dict[str, Any]], package: str) -> bool:
    """Whether *claims*, the claim form of one field of the package named
    *package*, state the fact of today's entry *base*: the same source (an
    archive's or a folder's Core Metadata by its file in it), the facets
    its ``Method`` stands for, the same ``Package`` and note."""
    if not claims or not all(is_claim(c) for c in claims):
        return False
    for claim in claims:
        if "source" not in base:
            if not _version_ok(base, claim, package):
                return False
            continue
        facets = METHOD_FACETS.get(str(base.get("method", "")), {})
        if not _label_ok(base, claim):
            return False
        if any(claim.get(k) != v for k, v in facets.items()):
            return False
        if "package" in base and claim.get("package") != base["package"]:
            return False
        if "note" in base and claim.get("note") != base["note"]:
            return False
    return True


def package_split(
    base: dict[str, Any], head: dict[str, list[dict[str, Any]]], package: str
) -> bool:
    """Whether the claims *head* (by field) stand for today's ``package``
    entry *base*: each field its text names, of the label (``None``: the
    package's file) and technique it names, of the package."""
    text = str(base.get("source") or base.get("note"))
    parts = PACKAGE_PARTS.get(text)
    if parts is None:
        return False
    for field, (label, techniques) in parts.items():
        claims = head.get(field) or []
        if not claims and (text, field) in OPTIONAL_PARTS:
            continue
        if len(claims) != 1 or not is_claim(claims[0]):
            return False
        claim = claims[0]
        if label is not None and claim.get("source") != label:
            return False
        if claim.get("technique") not in techniques:
            return False
        if label is not None and claim.get("package") != package:
            return False
    return True


def transparent(claim: dict[str, Any]) -> bool:
    """Whether *claim* is a transparent-manifest claim: one the comment
    line and the ``minimal`` detail leave out (R-2s)."""
    return (
        claim.get("kind") in _TRANSPARENT_KINDS
        and claim.get("asserter") == "originator"
        and claim.get("basis") == "declared"
        and not any(key in claim for key in _HOW)
    )


def source_only(left: str, right: str) -> bool:
    """Whether two conflict candidate lists differ only in their sources,
    the head's each a claim string."""
    one, two = json.loads(left), json.loads(right)
    if not (isinstance(one, list) and isinstance(two, list)) or len(one) != len(two):
        return False
    for a, b in zip(one, two, strict=True):
        rest = {k: v for k, v in a.items() if k != "source"}
        if rest != {k: v for k, v in b.items() if k != "source"}:
            return False
        if " | Kind: " not in str(b.get("source", "")):
            return False
    return True
