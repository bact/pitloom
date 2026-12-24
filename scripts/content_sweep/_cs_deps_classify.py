# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The compare of the dependency sweep (``--dependencies``): every
difference of one run between the base and the head SBOM, classified.

Per package (main and dependencies, by ``spdxId``): each entry of today's
form the base wrote is the same on the head, in the claim form stating
the same fact (``claim-form``), dropped by a ruling, kept under its new
key, or (comment lines) left out as a transparent claim; each head entry
the base has none of is a version claim, another added entry or a source
outcome. Properties, conflict records, relationships and every other
element must be equal but for the version ``unknown`` and a conflict
candidate's source in the claim form. Anything else is ``UNEXPLAINED``.

See also: ``_cs_deps_records.py`` (what is read), ``_cs_deps_rules.py``.
"""

from __future__ import annotations

import json
from typing import Any

from _cs_conflict_form import (
    VERSION_RULES,
    locked_versions_record,
    names_the_rule,
    of_package,
    same_conflict,
    states_the_version,
)
from _cs_deps_records import OUTCOME_MAP, PackageView, SbomView
from _cs_deps_rules import (
    ADDED,
    CLAIM_FORM,
    CONFLICT_RECORD,
    CONFLICT_RULE,
    CONFLICT_SOURCE,
    DROPPED,
    DROPPED_FIELDS,
    LIBRARY_PURPOSE,
    LOCKED_VERSIONS,
    OUTCOME,
    PACKAGE_SPLIT,
    PHANTOM_NOTE,
    RENAMED,
    RENAMED_SINGULAR,
    SHORT_FORM,
    SINGULAR,
    UNEXPLAINED,
    VERSION_ADDED,
    VERSION_GONE,
    Finding,
    entry_claims,
    is_claim,
    package_split,
    renamed,
    same_fact,
    source_only,
    transparent,
)

__all__ = ["classify_run"]

_LEGACY = "legacy"
_CLAIMS = "field"
_OUTCOME_LINE = "Source outcome/1: "
_UNKNOWN = '"unknown"'
#: The claim fields that may stand for today's ``package`` entry.
_PACKAGE_FIELDS = ("name", "version", "dependency", "primary_purpose")


class _Recorder:  # pylint: disable=too-few-public-methods
    """Adds the findings of one run to a list. A rule on an entry of a
    package with no conflict record (*disputed*, the fields of those it has;
    of its version, for the rule of a pin) is unexplained."""

    def __init__(self, run: str, found: list[Finding]) -> None:
        self.run, self.found = run, found
        self.disputed: set[str] = set()

    def __call__(
        self, cls: str, field: str, detail: str, base: Any = "", head: Any = ""
    ) -> None:
        of_pin = VERSION_RULES[1] in str(head)
        ruled = self.disputed & {"dependency_version"} if of_pin else self.disputed
        if cls == CONFLICT_RULE and not ruled:
            cls = UNEXPLAINED
        self.found.append(Finding(cls, self.run, field, detail, str(base), str(head)))


def _name(view: PackageView) -> str:
    return json.loads(view.props.get("name", '""'))


def _ruled(one: str, two: str) -> bool:
    """:func:`names_the_rule` of two entries, each as JSON text or as a
    comment's."""
    try:
        return names_the_rule(json.loads(one), json.loads(two), VERSION_RULES)
    except ValueError:
        return names_the_rule(one, two, VERSION_RULES)


def _base_entry(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    add: Any,
    field: str,
    value: str,
    head: dict[tuple[str, str], str],
    package: str,
    short: bool,
) -> None:
    """Classify today's statement entry *value* of *field* against *head*
    (the head's statement or comment entries, ``(map, field)``-keyed)."""
    if (_LEGACY, field) in head and head[(_LEGACY, field)] == value:
        return
    if _ruled(value, head.get((_LEGACY, field), "-")):
        add(CONFLICT_RULE, field, _LEGACY, value, head[(_LEGACY, field)])
        return
    if field in DROPPED_FIELDS:
        add(DROPPED, field, "no element holds the value", value)
        return
    key = renamed(field)
    base = entry_claims(value)[0]
    singular = field in SINGULAR
    if (_LEGACY, key) in head and head[(_LEGACY, key)] == value and key != field:
        cls = RENAMED_SINGULAR if singular else RENAMED
        add(cls, key, f"{field} -> {key}, kept form", value, head[(_LEGACY, key)])
        return
    if field == "package":
        _package_entry(add, value, base, head, package)
        return
    if (_CLAIMS, key) in head:
        claims = entry_claims(head[(_CLAIMS, key)])
        if same_fact(base, claims, package):
            cls, detail = CLAIM_FORM, ""
            if singular:
                cls, detail = RENAMED_SINGULAR, f"{field} -> {key}, claim form"
            add(cls, key, detail, value, head[(_CLAIMS, key)])
            return
        add(UNEXPLAINED, key, "claim states another fact", value, head[(_CLAIMS, key)])
        return
    if short:
        add(SHORT_FORM, key, "transparent claim not on the comment line", value)
        return
    add(UNEXPLAINED, key, "entry lost", value)


def _package_entry(
    add: Any,
    value: str,
    base: dict[str, Any],
    head: dict[tuple[str, str], str],
    package: str,
) -> None:
    """Classify today's ``package`` entry *value* (parsed: *base*): the
    head claims standing for it, a bundled library's under R-a."""
    parts = {
        name: entry_claims(head[(_CLAIMS, name)])
        for name in _PACKAGE_FIELDS
        if (_CLAIMS, name) in head
    }
    cls = UNEXPLAINED
    if package_split(base, parts, package):
        cls = PACKAGE_SPLIT
        if base.get("note") == PHANTOM_NOTE:
            cls = LIBRARY_PURPOSE
    add(cls, "package", "package -> " + ", ".join(sorted(parts)), value)


def _head_entry(add: Any, mapping: str, field: str, value: str) -> None:
    """Classify a head entry the base has no counterpart of."""
    if mapping == OUTCOME_MAP:
        cls = OUTCOME if "entry-unsupported" in value else UNEXPLAINED
        add(cls, OUTCOME_MAP, "source outcome", "", value)
        return
    claims = entry_claims(value)
    if field == "version" and all(is_claim(c) for c in claims):
        add(VERSION_ADDED, field, claims[0].get("kind", ""), "", value)
        return
    add(ADDED, field, mapping, "", value)


def _comment_map(view: PackageView) -> dict[tuple[str, str], str]:
    """The comment entries as statement-like ``(map, field)`` keys: line
    ``v1`` as ``legacy``, ``v2`` as ``field``; outcome lines apart."""
    out: dict[tuple[str, str], str] = {}
    for (line, field), texts in view.comment.items():
        if line == "other":
            for text in texts:
                if text.startswith(_OUTCOME_LINE):
                    out[(OUTCOME_MAP, text)] = text
                else:
                    out[("other", text)] = text
            continue
        mapping = _LEGACY if line == "v1" else _CLAIMS
        out[(mapping, field)] = " \n ".join(texts)
    return out


def _transparent_field(reference: PackageView | None, key: str) -> bool:
    """Whether the head's reference run (``annotation-full``) has claims of
    *key* on this package, every one transparent."""
    if reference is None or (_CLAIMS, key) not in reference.statement:
        return False
    return all(
        transparent(c) for c in entry_claims(reference.statement[(_CLAIMS, key)])
    )


def _entries(
    add: Any,
    pair: tuple[dict[tuple[str, str], str], dict[tuple[str, str], str]],
    package: str,
    reference: PackageView | None,
) -> None:
    base, head = pair
    matched: set[tuple[str, str]] = set()
    for (mapping, field), value in sorted(base.items()):
        if mapping != _LEGACY:
            later = head.get((mapping, field), "-")
            if _ruled(value, later):
                add(CONFLICT_RULE, field, mapping, value, later)
            elif later != value:
                add(UNEXPLAINED, field, f"{mapping} entry changed", value, later)
            matched.add((mapping, field))
            continue
        key = renamed(field)
        matched |= {(_LEGACY, field), (_LEGACY, key), (_CLAIMS, key)}
        if field == "package" and (_LEGACY, field) not in head:
            matched |= {(_CLAIMS, name) for name in _PACKAGE_FIELDS}
        _base_entry(
            add, field, value, head, package, _transparent_field(reference, key)
        )
    for (mapping, field), value in sorted(head.items()):
        if (mapping, field) not in matched:
            _head_entry(add, mapping, field, value)


def _props(add: Any, base: PackageView, head: PackageView) -> None:
    for key in sorted(set(base.props) | set(head.props)):
        one, two = base.props.get(key), head.props.get(key)
        if one == two:
            continue
        if key == "software_packageVersion" and one == _UNKNOWN and two is None:
            add(VERSION_GONE, key, "", one)
            continue
        add(UNEXPLAINED, key, "property changed", one or "-", two or "-")


def _version_stands(said: Any, head: PackageView) -> bool:
    """:func:`states_the_version` of the package *head*."""
    version = json.loads(head.props.get("software_packageVersion", '""'))
    entry = head.statement.get((_CLAIMS, "version"))
    return states_the_version(said, version, entry and json.loads(entry))


def _conflicts(add: Any, base: PackageView, head: PackageView) -> None:
    for field in sorted(set(base.conflicts) | set(head.conflicts)):
        one, two = base.conflicts.get(field), head.conflicts.get(field)
        if one == two:
            continue
        if one is not None and two is not None:
            if source_only(one, two):
                add(CONFLICT_SOURCE, field, "", one, two)
                continue
            said = json.loads(two)
            if (
                of_package(said, _name(head))
                and same_conflict(json.loads(one), said, field=field)
                and (field != "dependency_version" or _version_stands(said, head))
            ):
                add(CONFLICT_RECORD, field, "", one, two)
                continue
        if locked_versions_record(
            one, None if two is None else json.loads(two), field=field
        ):
            add(LOCKED_VERSIONS, field, "", "-", two)
            continue
        add(UNEXPLAINED, field, "conflict record changed", one or "-", two or "-")


def classify_run(
    run: str, pair: tuple[SbomView, SbomView], reference: SbomView | None
) -> list[Finding]:
    """Every difference of the run *run* between *pair* (base, head),
    classified; *reference* is the head's ``annotation-full`` run of the
    same input (``None``: none), which says whether a claim left off a
    comment line is transparent."""
    base, head = pair
    found: list[Finding] = []
    add = _Recorder(run, found)
    for ident in sorted(set(base.packages) | set(head.packages)):
        if ident not in base.packages or ident not in head.packages:
            add(UNEXPLAINED, "-", f"package {ident} on one side only")
            continue
        one, two = base.packages[ident], head.packages[ident]
        ref = None if reference is None else reference.packages.get(ident)
        add.disputed = set(two.conflicts)
        _props(add, one, two)
        _conflicts(add, one, two)
        _entries(add, (one.statement, two.statement), _name(one), None)
        _entries(add, (_comment_map(one), _comment_map(two)), _name(one), ref)
    for ident in sorted(set(base.elements) | set(head.elements)):
        if base.elements.get(ident) != head.elements.get(ident):
            add(UNEXPLAINED, "-", f"element {ident} differs")
    return found
