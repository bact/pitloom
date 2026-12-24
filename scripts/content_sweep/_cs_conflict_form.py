# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A conflict record in both of its forms, for the sweeps that compare them.

``conflict/1`` lists its ``candidates``, each with a ``value``, a ``role``
and a ``source`` (a provenance string); ``conflict/2`` lists each
``candidate`` with the facets of its claim, a ``status`` and, for the one
kept, its ``slot`` and ``rule``. The two author options are one record in
the first form and two in the second.

See also: ``_cs_project_classify.py`` and ``_cs_deps_classify.py`` (the
compares), ``_cs_remote_conflict.py`` (a base model's record, which says
more), ``_cs_segments.py`` (a provenance string read back).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from typing import Any

from _cs_segments import segments
from packaging.version import InvalidVersion, Version

__all__ = [
    "KEPT_RULE",
    "VERSION_RULES",
    "candidates_of",
    "conflict_field",
    "locked_versions_record",
    "names_the_rule",
    "of_package",
    "same_conflict",
    "same_conflict_element",
    "same_version_element",
    "states_the_version",
]

#: The rule a project field's kept value names.
KEPT_RULE = "source-order"
#: The rule a dependency's version names.
_PIN_RULE = "explicit-pin"
#: Every rule an entry of a dependency or of the project names.
VERSION_RULES = (KEPT_RULE, _PIN_RULE)
#: What ``conflict/1`` calls a dependency's version.
_DEPENDENCY_VERSION = "dependency_version"
#: A ``conflict/2`` field -> the name ``conflict/1`` gives it.
_FIELDS = {"author": "authors"}
#: The kinds of source that lock a version.
_LOCK_KINDS = ("lock-file", "pin-file")
#: The locks that agree, at the end of an entry's comment text.
_AGREES_TEXT = re.compile(
    r" \| Agrees: (?:pylock(?:\.[^|.]+)?\.toml|[\w.]+\.lock|requirements\.txt)$"
)
#: What the rule of a pin adds to a comment, wherever its entry stands in it.
_PIN_TEXT = re.compile(rf"(?:{_AGREES_TEXT.pattern[:-1]})? \| Rule: {_PIN_RULE}")
#: An asserter -> the ``role`` a ``conflict/1`` candidate has for it.
_ROLES = {
    None: "declared",
    "originator": "declared",
    "sbom-tool": "detected",
    "other-party": "externalReported",
}
#: The facets of a candidate that are not of its source.
_OWN = ("value", "status", "slot", "rule", "value_type", "ref")


def conflict_field(said: Mapping[str, Any]) -> str:
    """The field of the conflict statement *said*, by one name for both
    forms."""
    field = str(said.get("field", ""))
    if "candidate" in said and said.get("rule") == {field: _PIN_RULE}:
        return _DEPENDENCY_VERSION
    return _FIELDS.get(field, field) if "candidate" in said else field


def candidates_of(said: Mapping[str, Any]) -> list[Any]:
    """The candidates of the conflict statement *said*, as it writes them."""
    found = said.get("candidate", said.get("candidates"))
    return found if isinstance(found, list) else [found]


def _stated(candidate: Mapping[str, Any]) -> tuple[Any, Any, Any]:
    """A ``conflict/2`` *candidate* as its value, role and source label."""
    role = _ROLES.get(candidate.get("asserter"))
    return candidate.get("value"), role, candidate.get("source")


def _facets(source: str) -> dict[str, str]:
    """The facets of a claim string, by the name a statement gives each."""
    return {key.lower(): value for key, sep, value in segments(source) if sep}


def _same_source(one: str, two: Mapping[str, Any]) -> bool:
    """Whether the string *one* and the candidate *two* name one source:
    every facet, when *one* is a claim string; else its label, or for an
    installed file (``Source: x.egg-info | File: PKG-INFO``, or the other
    way round) both names."""
    said = _facets(one)
    if "file" in said:
        return {said["source"], said["file"]} == {
            two.get("container"),
            two.get("source"),
        }
    if "kind" not in said:
        return said.get("source", one) == two.get("source")
    held = {
        key: ", ".join(value) if isinstance(value, list) else value
        for key, value in two.items()
        if key not in _OWN
    }
    return said == held


def _standing(candidate: Mapping[str, Any]) -> tuple[Any, ...]:
    """What became of a ``conflict/2`` *candidate*, where and by which rule."""
    return tuple(candidate.get(key) for key in ("status", "slot", "rule"))


#: What :func:`_standing` is of the version kept and of one passed over.
_KEPT_PIN = ("selected", "version", _PIN_RULE)
_PASSED = ("passed-over", None, None)
#: The start of a range, which is no version.
_COMPARISONS = ("<", ">", "!", "~", "=")


#: What a candidate of a version may say that its old claim string did not.
_SAID_NOW = {"method", "location", "package"}


def _same_side(one: Mapping[str, Any], two: Mapping[str, Any], value: Any) -> bool:
    """Whether *two*, a candidate (or a source that agrees with one) of
    *value*, says all the ``conflict/1`` candidate *one* does and adds no
    more than :data:`_SAID_NOW`. How the declared list was read (its
    technique) is on the ``dependency`` entry alone."""
    before = _facets(str(one["source"]))
    if before.get("kind") not in _LOCK_KINDS:
        before.pop("technique", None)
    after = {key: two[key] for key in two if key not in {*_OWN, "agrees"}}
    return (
        (one["value"], one["role"]) == (value, _ROLES.get(two.get("asserter")))
        and before == {key: after.get(key) for key in before}
        and set(after) - set(before) <= _SAID_NOW
        and after.get("method", "parsed") == "parsed"
    )


def _same_version_conflict(one: list[Any], two: list[Any]) -> bool:
    """Whether *two* state the versions of a dependency *one* do: the same
    values, each of its source, none lost and none added, one of them kept by
    the rule. The lock's version may be the kept pin's instead, which then
    names the lock among the sources that agree."""
    if [_standing(c) for c in two] != [_KEPT_PIN] + [_PASSED] * (len(two) - 1):
        return False
    kept, *passed = two
    sides = [(side, kept["value"]) for side in kept.get("agrees") or [kept]]
    left = list(one)
    for side, value in [*sides, *((c, c["value"]) for c in passed)]:
        found = next((c for c in left if _same_side(c, side, value)), None)
        if found is None:
            return False
        left.remove(found)
    ranges = [c.get("value_type") == "specifier" for c in two]
    return not left and ranges == [
        str(c["value"]).startswith(_COMPARISONS) for c in two
    ]


def _release(version: str) -> Any:
    """*version* as PEP 440 compares it, itself when it is none."""
    try:
        return Version(version)
    except InvalidVersion:
        return version


def states_the_version(said: Any, version: str, entry: Any) -> bool:
    """Whether the version kept among *said*, ``conflict/2`` candidates, is
    the *version* the package has, from the source its *entry* of the
    version (``None``: none written) names, in every facet but the note."""
    kept = [c for c in said if c.get("status") == "selected"]
    if len(kept) != 1 or _release(str(kept[0]["value"])) != _release(version):
        return False
    plain = {k: v for k, v in kept[0].items() if k not in {*_OWN, "note"}}
    return entry is None or plain == {
        k: v for k, v in entry.items() if k not in ("note", "rule")
    }


def of_package(candidates: Any, name: str) -> bool:
    """Whether each of *candidates* that names a package names *name*."""
    named = {c.get("package") for c in candidates if isinstance(c, dict)} - {None}
    return named <= {re.sub(r"[-_.]+", "-", name).lower()}


def locked_versions_record(one: Any, two: Any, *, field: str) -> bool:
    """Whether *two*, with nothing (*one*) before it, is the record of a
    package a lock pins at several versions, or of several such packages: no
    version kept, two at least of each package, each once."""
    if one is not None or field != "locked_dependency" or not isinstance(two, list):
        return False
    found = Counter((c.get("package"), c.get("value")) for c in two)
    packages = Counter(package for package, _ in found)
    return (
        bool(two)
        and all(
            (*_standing(c), c.get("value_type")) == (*_PASSED, "version") for c in two
        )
        and max(found.values()) == 1
        and None not in packages
        and all(c.get("source") for c in two)
        and min(packages.values()) > 1
    )


def same_conflict(one: Any, two: Any, *, field: str) -> bool:
    """Whether *two*, ``conflict/2`` candidates, state what *one*, the
    ``conflict/1`` ones, do: the same values, roles and sources, none lost
    and none added, the first of *one* kept, and each kept value with its
    slot and rule. Of the *field* ``license`` it may be that none is kept (a
    licence file's stands): then none has a slot or a rule."""
    if not (isinstance(one, list) and isinstance(two, list) and one and two):
        return False
    if not all(isinstance(c, dict) and "role" in c for c in one):
        return False
    if not all(isinstance(c, dict) and "status" in c for c in two):
        return False
    if field == _DEPENDENCY_VERSION:
        return _same_version_conflict(one, two)
    none_kept = field == "license" and not any(
        c["status"] == "selected" or "slot" in c or "rule" in c for c in two
    )
    left = list(two)
    for candidate in one:
        found = next(
            (
                c
                for c in left
                if _stated(c)[:2] == (candidate.get("value"), candidate["role"])
                and _same_source(str(candidate.get("source", "")), c)
            ),
            None,
        )
        if found is None:
            return False
        left.remove(found)
        if candidate is one[0] and found["status"] != "selected" and not none_kept:
            return False
    kept = Counter(c["status"] for c in two)["selected"]
    ruled = [c for c in two if c.get("slot") and c.get("rule") == KEPT_RULE]
    return not left and kept == len(ruled) and (kept > 0 or none_kept)


def same_conflict_element(one: str | None, two: str | None) -> bool:
    """Whether the elements *one* and *two*, each as JSON text, are one
    conflict Annotation in the two forms: :func:`same_conflict` of their
    statements, and nothing else of them differs."""
    nodes = [json.loads(text or "{}") for text in (one, two)]
    said = [json.loads(node.pop("statement", "{}")) for node in nodes]
    if nodes[0] != nodes[1] or any(s.get("kind") != "conflict" for s in said):
        return False
    field = conflict_field(said[0])
    return field == conflict_field(said[1]) and same_conflict(
        candidates_of(said[0]), candidates_of(said[1]), field=field
    )


def same_version_element(one: str | None, two: str | None) -> bool:
    """Whether the element *two* is *one*, each as JSON text, but for the
    entry of its version, which also names the rule of a pin (and the lock
    that agrees): a package's comment, or its ``fields`` Annotation."""
    if one is None or two is None:
        return False
    nodes = [json.loads(text) for text in (one, two)]
    comments = [node.pop("comment", "") for node in nodes]
    if nodes[0] == nodes[1]:
        return comments[0] == _PIN_TEXT.sub("", comments[1])
    said = [json.loads(node.pop("statement", "{}")) for node in nodes]
    if any(s.get("kind") != "fields" for s in said):
        return False
    entries = [s["field"].pop("version", None) for s in said]
    return (nodes[0], said[0], comments[0]) == (nodes[1], said[1], comments[1]) and (
        names_the_rule(*entries, (_PIN_RULE,))
    )


def _without_rule(entry: Any, rule: str) -> Any:
    """*entry* (a statement's record or a comment's text) without *rule*, and
    a pin's (``explicit-pin``) without those that agree: it names the lock."""
    pinned = rule == _PIN_RULE
    if isinstance(entry, dict) and entry.get("rule") == rule:
        locks = all(a.get("kind") in _LOCK_KINDS for a in entry.get("agrees", ()))
        said = ("rule", "agrees") if pinned and locks else ("rule",)
        return {key: value for key, value in entry.items() if key not in said}
    if isinstance(entry, str):
        text = entry.removesuffix(f" | Rule: {rule}")
        return _AGREES_TEXT.sub("", text) if pinned and text != entry else text
    if isinstance(entry, list):
        return [_without_rule(item, rule) for item in entry]
    return entry


def names_the_rule(one: Any, two: Any, rules: tuple[str, ...] = (KEPT_RULE,)) -> bool:
    """Whether the entry *two* is *one* that also names the rule, one of
    *rules*, its value was kept by."""
    return one != two and any(_without_rule(two, rule) == one for rule in rules)
