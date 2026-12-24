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
from pathlib import Path
from typing import Any, NamedTuple

from _cs_conflict_form import KEPT_RULE
from _cs_segments import segments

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
#: A ``conflict/1`` record as ``conflict/2``; its rule on the kept entry.
CONFLICT_RECORD = "conflict-record-2"
CONFLICT_RULE = "conflict-rule"
#: The record of a package a lock pins at several versions.
LOCKED_VERSIONS = "locked-versions-record"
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
    CONFLICT_RECORD,
    CONFLICT_RULE,
    LOCKED_VERSIONS,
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
#: A facet a part's claim must hold with any value, and the facets that
#: must equal the package named (``Package``) or the bundled library's
#: file (the ``name`` claim's ``Source``).
PRESENT = "<present>"
PACKAGE = "<package>"
LIBRARY_FILE = "<library file>"
_PIP = {"source": "pipdeptree", "kind": "environment", "package": PACKAGE}
_PIP_TOOL = {**_PIP, "tool": PRESENT, "asserter": "sbom-tool"}
_LIBRARY = {
    "source": LIBRARY_FILE,
    "kind": "artifact-name",
    "asserter": "sbom-tool",
    "method": "synthesized",
    "basis": "inferred",
}
#: Today's ``package`` entry -> the claim fields that stand for it, by its
#: text, each with the facets its ruling gives (a facet ``None``: absent;
#: several forms: any one): pipdeptree's package (its name, version and
#: edge: required by another package, else under the root, R-b); a bundled
#: library (its name, its purpose and, in a vendoring directory only, its
#: edge, R-a).
PHANTOM_NOTE = "Phantom dependency bundled in distribution artifact"
PIPDEPTREE_PACKAGE = "pipdeptree (deployed environment)"
PACKAGE_PARTS: dict[str, dict[str, tuple[dict[str, Any], ...]]] = {
    PIPDEPTREE_PACKAGE: {
        "name": (
            {
                **_PIP,
                "tool": PRESENT,
                "asserter": "originator",
                "basis": "declared",
                "method": None,
                "technique": None,
            },
        ),
        "version": (
            {
                **_PIP_TOOL,
                "method": "derived",
                "technique": "environment-inspection",
                "basis": "measured",
            },
        ),
        "dependency": (
            {
                **_PIP_TOOL,
                "method": "matched",
                "technique": "installed-requirement-match",
                "basis": "detected",
            },
            {**_PIP_TOOL, "method": "derived", "technique": None, "basis": "measured"},
        ),
    },
    PHANTOM_NOTE: {
        "name": ({**_LIBRARY, "technique": "file-name-stem"},),
        "primary_purpose": ({**_LIBRARY, "technique": "library-file-suffix"},),
        "dependency": ({**_LIBRARY, "technique": "bundled-library"},),
    },
}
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
    case), each value read back (:func:`_cs_segments.segments`); text with
    no key is a note."""
    out: dict[str, Any] = {}
    for key, sep, value in segments(text):
        if sep and key[:1].isupper() and " " not in key.strip():
            out[key.strip().lower()] = value
        else:
            part = f"{key}{sep}{value}"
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


def in_vendor_directory(filename: str) -> bool:
    """Whether *filename* is in a directory a vendoring tool writes: the
    rule of ``pitloom.extract.binary.in_vendor_directory``, copied (this
    module never imports the Pitloom it tests; a test holds the two
    equal)."""
    for part in Path(filename).parts[:-1]:
        if part.endswith(".libs") or part == ".dylibs":
            return True
    return False


def _facet_ok(value: Any, want: Any, wanted: dict[str, str]) -> bool:
    """Whether a claim's facet *value* is what the part wants: present,
    the value a marker names (*wanted*), absent (``None``) or equal."""
    if want == PRESENT:
        return value is not None
    return value == wanted.get(str(want), want)


def _fits(
    claims: list[dict[str, Any]],
    forms: tuple[dict[str, Any], ...],
    wanted: dict[str, str],
) -> bool:
    """Whether *claims* are one claim of one of the *forms*."""
    if len(claims) != 1 or not is_claim(claims[0]):
        return False
    claim = claims[0]
    return any(
        all(_facet_ok(claim.get(k), v, wanted) for k, v in form.items())
        for form in forms
    )


def _parts(
    text: str, head: dict[str, list[dict[str, Any]]]
) -> dict[str, tuple[dict[str, Any], ...]]:
    """The parts today's entry *text* stands for in *head*: a bundled
    library's edge only when its file is in a vendoring directory (R-a)."""
    parts = dict(PACKAGE_PARTS.get(text, {}))
    if text == PHANTOM_NOTE and not in_vendor_directory(_library_file(head)):
        del parts["dependency"]
    return parts


def _library_file(head: dict[str, list[dict[str, Any]]]) -> str:
    names = head.get("name")
    if not names:
        return ""
    return str(names[0].get("source", ""))


def package_split(
    base: dict[str, Any], head: dict[str, list[dict[str, Any]]], package: str
) -> bool:
    """Whether the claims *head* (by field) stand for today's ``package``
    entry *base*: each field its text names, in a form its ruling gives,
    of the package; no field its ruling leaves out."""
    text = str(base.get("source") or base.get("note"))
    parts = _parts(text, head)
    if not parts:
        return False
    if any(head.get(field) for field in set(PACKAGE_PARTS[text]) - set(parts)):
        return False
    wanted = {PACKAGE: package, LIBRARY_FILE: _library_file(head)}
    return all(
        _fits(head.get(field) or [], forms, wanted) for field, forms in parts.items()
    )


def transparent(claim: dict[str, Any]) -> bool:
    """Whether *claim* is a transparent-manifest claim: one the comment
    line and the ``minimal`` detail leave out (R-2s)."""
    return (
        claim.get("kind") in _TRANSPARENT_KINDS
        and claim.get("asserter") == "originator"
        and claim.get("basis") == "declared"
        and not any(key in claim for key in _HOW)
        and claim.get("rule") != KEPT_RULE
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
