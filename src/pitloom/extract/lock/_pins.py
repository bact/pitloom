# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Exact-pin handling shared by the lock and requirements extractors:
grouping entries by canonical name, judging a specifier or a requirement
string, and resolving pins that name one project more than once.

See also: :mod:`pitloom.extract.lock.common`, which re-exports these names.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator, Set
from pathlib import Path
from typing import Any, Literal, TypeVar

from packaging.requirements import InvalidRequirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name

from pitloom.core.pep440 import parse_version
from pitloom.core.pep508 import parse_requirement
from pitloom.core.value_strength import is_placeholder
from pitloom.extract.lock._common_warnings import (
    note_several_versions,
    warn_conflicting_versions,
)
from pitloom.messages.dependencies import say_locked_placeholder
from pitloom.messages.lock_files import VERSIONS_FILE_LINE, Said, say_lock_entry

log = logging.getLogger(__name__)

_CanonicalGroupT = TypeVar("_CanonicalGroupT", bound=tuple[str, ...])


def group_by_canonical_name(
    items: Iterable[_CanonicalGroupT],
) -> dict[str, list[_CanonicalGroupT]]:
    """Group tuples by their PEP 503-canonical first element (the name),
    keeping file order across and within groups. Generic over tuple arity.
    What a multi-entry group means is the caller's decision.
    """
    # ``Flask==1.0`` and ``flask==2.0`` name one package: a "more than one
    # version" check must group on the canonical name.
    by_canonical: dict[str, list[_CanonicalGroupT]] = {}
    for item in items:
        by_canonical.setdefault(canonicalize_name(item[0]), []).append(item)
    return by_canonical


#: Operators that pin one release: ``==`` and arbitrary equality ``===``.
_EXACT_PIN_OPERATORS = frozenset({"==", "==="})


def is_same_version(v1: str, v2: str) -> bool:
    """Whether two versions are the same release under PEP 440 (``"1.0"``
    equals ``"1.0.0"``); exact string comparison when either does not parse
    (e.g. a ``===`` string, or one with an overlong number: see
    :func:`pitloom.core.pep440.parse_version`).
    """
    first, second = parse_version(v1), parse_version(v2)
    if first is None or second is None:
        return v1 == v2
    return first == second


def single_exact_pin(specifier_set: SpecifierSet) -> tuple[str, str] | None:
    """``(operator, version)`` when *specifier_set* is exactly one ``==`` or
    ``===`` specifier, else ``None`` (a range, several specifiers or a
    ``==2.31.*`` prefix match). The caller builds the ``SpecifierSet``.
    """
    specifiers = list(specifier_set)
    if (
        len(specifiers) != 1
        or specifiers[0].operator not in _EXACT_PIN_OPERATORS
        or "*" in specifiers[0].version
    ):
        return None
    return specifiers[0].operator, specifiers[0].version


def parse_exact_pin_requirement(req_str: str) -> tuple[str, str, str] | None:
    """Parse a PEP 508 dependency string and return ``(name, operator, version)``
    when it represents a single exact ``==`` or ``===`` pin without a direct URL
    reference, or ``None`` otherwise."""
    try:
        req = parse_requirement(req_str)
    except (InvalidRequirement, TypeError):
        return None
    if req.url is not None:
        return None
    pin = single_exact_pin(req.specifier)
    if pin is None:
        return None
    op, version = pin
    return req.name, op, version


def canonical_name_and_pinned_version(dep: str) -> tuple[str, str] | None:
    """``(canonical name, version)`` of an exact-pin string such as the
    ``name==version`` the pin extractors emit, else ``None``. Used by the
    hash companions (:mod:`pitloom.extract.lock.pylock_hash` and siblings).
    """
    parsed = parse_exact_pin_requirement(dep)
    if parsed is None:
        return None
    name, _op, version = parsed
    return canonicalize_name(name), version


def _pin_operator(pin: tuple[str, str] | tuple[str, str, str]) -> str:
    """*pin*'s operator, ``"=="`` for a ``(name, version)`` pair."""
    return pin[1] if len(pin) == 3 else "=="


def _same_pin(
    pin: tuple[str, str] | tuple[str, str, str], op: str, version: str
) -> bool:
    """Whether *pin* names the release ``(op, version)`` does: PEP 440
    equality, except that a ``===`` (arbitrary equality) on either side
    compares the exact string (``===1.0`` is not ``1.0.0``)."""
    if "===" in (op, _pin_operator(pin)):
        return pin[-1] == version
    return is_same_version(pin[-1], version)


def distinct_versions(
    pins: Iterable[tuple[str, str] | tuple[str, str, str]],
) -> tuple[str, ...]:
    """The version of each release of *pins* (one package's ``(name,
    version)`` pairs, ``==``, or ``(name, op, version)`` triples), sorted:
    two that name one release (:func:`_same_pin`: ``1.0`` and ``1.0.0``)
    are one, the first by the sort of the pins, whatever order they were
    met in."""
    kept: list[tuple[str, str, str]] = []
    for name, op, version in sorted(
        (pin[0], _pin_operator(pin), pin[-1]) for pin in pins
    ):
        if not any(_same_pin(seen, op, version) for seen in kept):
            kept.append((name, op, version))
    return tuple(sorted(version for _, _, version in kept))


def _real_pins(
    pins: Iterable[tuple[str, str] | tuple[str, str, str]], file_label: str
) -> list[tuple[str, str] | tuple[str, str, str]]:
    """*pins* but those whose version is a placeholder (``===UNKNOWN``: the
    ``pin`` row of :mod:`pitloom.core.value_strength`), which name no
    release: never a candidate, so one neither conflicts with a real pin
    nor is kept alone. Each dropped package is said once
    (``dependency-pin-conflict/placeholder``)."""
    real: list[tuple[str, str] | tuple[str, str, str]] = []
    said: set[str] = set()
    for pin in pins:
        if is_placeholder("pin", pin[-1]):
            say_locked_placeholder(
                log, file_label, pin[0], f"{_pin_operator(pin)}{pin[-1]}", said=said
            )
        else:
            real.append(pin)
    return real


def packages_named(packages: object, wanted: Set[str]) -> Iterator[dict[str, Any]]:
    """The table entries of a lock's package list whose ``name`` is one of
    *wanted* (PEP 503 names), in file order; anything else is skipped
    silently (the runtime-closure pass already warned about it)."""
    for raw in packages if isinstance(packages, list) else []:
        if (
            isinstance(raw, dict)
            and isinstance(raw.get("name"), str)
            and canonicalize_name(raw["name"]) in wanted
        ):
            yield raw


def other_versions(
    package: str, versions: tuple[str, ...], entries: object
) -> tuple[str, ...]:
    """The releases of *package* that the ``[[package]]`` tables *entries* of a
    lock state, whatever their group or source, but for *versions*."""
    stated = [
        (package, entry["version"])
        for entry in packages_named(entries, frozenset({canonicalize_name(package)}))
        if isinstance(entry.get("version"), str)
        and not is_placeholder("version", entry["version"])
        and not any(is_same_version(entry["version"], one) for one in versions)
    ]
    return distinct_versions(stated)


def resolve_pinned_dependencies(
    pins: Iterable[tuple[str, str] | tuple[str, str, str]],
    lock_file: str | Path,
    *,
    on_conflict: Literal["skip", "abort"] = "skip",
    said: Said | None = None,
    entries: object = None,
) -> list[str] | None:
    """Group pins by canonical name and format each as ``name<op>version``
    (``==`` for a ``(name, version)`` pair).

    A pin whose version is a placeholder (``===UNKNOWN``) is dropped first
    (:func:`_real_pins`): it names no release, so the declared requirement
    stands for that package.

    Parameters:
        pins: ``(name, version)`` pairs or ``(name, op, version)`` triples.
        lock_file: Label for log messages (a name or a path).
        on_conflict: What to do when a name has several distinct PEP 440
            versions: ``"skip"`` warns and omits that package (lock files);
            ``"abort"`` warns and returns ``None``, disqualifying the whole
            file (``requirements.txt``).
        said: A per-run memo: a package skipped with the same versions in
            two passes over one lock is said once.
        entries: The lock's ``[[package]]`` tables, for the versions it holds
            that are not in *pins* (:func:`other_versions`).
    """
    file_label = lock_file.name if isinstance(lock_file, Path) else str(lock_file)
    dependencies: list[str] = []
    real_pins = _real_pins(pins, file_label)
    for group in group_by_canonical_name(real_pins).values():
        first = group[0]
        name = first[0]
        version = first[-1]
        op = _pin_operator(first)
        conflicting_versions = {
            item[-1] for item in group if not _same_pin(item, op, version)
        }
        all_versions = {item[-1] for item in group}

        if conflicting_versions:
            if on_conflict == "abort":
                say_lock_entry(
                    log,
                    VERSIONS_FILE_LINE,
                    file=file_label,
                    package=name,
                    dropped=frozenset(all_versions),
                )
                return None
            warn_conflicting_versions(file_label, name, all_versions, said=said)
            versions = distinct_versions(group)
            others = other_versions(name, versions, entries)
            note_several_versions(name, versions, others)
            continue
        dependencies.append(f"{name}{op}{version}")
    return dependencies
