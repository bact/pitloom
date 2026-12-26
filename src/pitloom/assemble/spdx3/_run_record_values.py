# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The values of an element that a default of the run record stands for, and
what a fold of two elements does to them.

A value is a ``(field, value)`` pair: each hash of ``verified_using``, the
Package URL, and a Hub model's page URL (``extra_data.hf.url``).

See also: :mod:`pitloom.assemble.spdx3._run_record` (the defaults) and
:mod:`pitloom.assemble.spdx3._run_record_merge` (the merge).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._run_record import (
    APPLIES_TO_TYPES,
    DEFAULTS,
    HUB_URL_FIELD,
    PACKAGE_URL_FIELD,
    default_kinds,
)
from pitloom.assemble.spdx3._run_record_check import default_words
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.core.hub_areas import HUB_BASE_URL
from pitloom.core.model_stub import BASE_MODEL_REF_COMMENT

__all__ = [
    "Fragment",
    "Touched",
    "Value",
    "composed_values",
    "covered_fields",
    "element_hashes",
    "fold_effect",
    "held_values",
    "present_values",
    "readable_fields",
    "worth_leaving",
]

#: A value of an element: its field, and the value (a hash is
#: ``(algorithm, value)``, anything else a text).
Value = tuple[str, Any]


def element_hashes(element: object) -> frozenset[tuple[str, str]]:
    """``(algorithm, value)`` of each hash in *element*'s ``verifiedUsing``,
    the algorithm as the last part of its IRI."""
    found = set()
    for digest in getattr(element, "verifiedUsing", None) or ():
        algorithm = str(getattr(digest, "algorithm", "")).rsplit("/", 1)[-1]
        value = getattr(digest, "hashValue", None)
        if algorithm and isinstance(value, str):
            found.add((algorithm, value))
    return frozenset(found)


def _page_urls(element: object) -> frozenset[str]:
    """The locators of *element*'s ``altWebPage`` references, less the one that
    marks a base-model stub: its URL is one a source states of a base model, not
    the page of a model read from the Hub."""
    return frozenset(
        str(locator)
        for ref in getattr(element, "externalRef", None) or ()
        if ref.externalRefType == spdx3.ExternalRefType.altWebPage
        and ref.comment != BASE_MODEL_REF_COMMENT
        for locator in ref.locator
    )


def _hub_url(element: object) -> str | None:
    """The page URL of *element* when it is a Hub model read from the Hub: a
    model with no hash whose page is ``<Hub>/<its name>``, as the Hub route
    composes it. A model file that states a page of its own has a hash, and a
    base-model stub's reference is marked (:func:`_page_urls`)."""
    if not isinstance(element, spdx3.ai_AIPackage) or element_hashes(element):
        return None
    url = f"{HUB_BASE_URL}/{element.name}"
    return url if url in _page_urls(element) else None


def held_values(element: object) -> frozenset[Value]:
    """The values of *element* a default may stand for."""
    found: set[Value] = {(VERIFIED_USING_FIELD, h) for h in element_hashes(element)}
    purl = getattr(element, "software_packageUrl", None)
    if isinstance(purl, str) and purl:
        found.add((PACKAGE_URL_FIELD, purl))
    url = _hub_url(element)
    if url:
        found.add((HUB_URL_FIELD, url))
    return frozenset(found)


def present_values(element: object, values: Iterable[Value]) -> set[Value]:
    """Those of *values* that *element* still holds, after its folds. A hash
    is always kept: the entry names each one a default stood for."""
    purl = getattr(element, "software_packageUrl", None)
    pages = _page_urls(element)
    return {
        (name, value)
        for name, value in values
        if name == VERIFIED_USING_FIELD
        or (name == PACKAGE_URL_FIELD and value == purl)
        or (name == HUB_URL_FIELD and value in pages)
    }


def composed_values(element: object, values: Iterable[Value]) -> frozenset[Value]:
    """The composed identifiers among *values* that *element* still holds."""
    known = [value for value in values if value[0] != VERIFIED_USING_FIELD]
    return frozenset(present_values(element, known))


def _applies(element: object, name: str) -> bool:
    """Whether the default of *name* may hold for *element*'s type."""
    words = DEFAULTS[name].applies_to
    return type(element).__name__ in {APPLIES_TO_TYPES[w] for w in words}


def covered_fields(
    statement: Mapping[str, Any], element: spdx3.Element
) -> tuple[str, ...]:
    """The fields whose default in the run record *statement* names
    *element*'s type."""
    kind = type(element).__name__
    return tuple(f for f in DEFAULTS if kind in default_kinds(statement, f))


def readable_fields(statement: Mapping[str, Any], element: spdx3.Element) -> set[str]:
    """The fields whose default in *statement* names *element*'s type and holds
    no word this version does not know."""
    fields = covered_fields(statement, element)
    return {f for f in fields if not default_words(statement, f)}


def worth_leaving(element: spdx3.Element) -> bool:
    """Whether taking *element* out of a scope changes what the SBOM says: a
    file or a model (its hashes, or a later one's), or any element holding a
    value a default may stand for."""
    return _applies(element, VERIFIED_USING_FIELD) or bool(held_values(element))


def _of(values: Iterable[Value], name: str) -> set[Any]:
    return {value for field_name, value in values if field_name == name}


def fold_effect(
    survivor: spdx3.Element,
    before: frozenset[Value],
    incoming: frozenset[Value],
    theirs: set[str],
) -> tuple[bool, bool]:
    """What folding an element of values *incoming* into *survivor*, of
    values *before*, did: ``(mixed, join)``. *theirs*: the fields whose
    default, read whole, reaches the folded element, or that it holds an entry
    a merge wrote out of. A value either held is still one when the survivor's
    name no longer tells it (a Hub model's page).

    *mixed*: the survivor's hashes are not those both runs wrote, or it gained
    an identifier the folded element's run does not cover. *join*: every
    identifier it holds is one the folded element holds, so that element's
    run records may reach it."""
    after = held_values(survivor) | composed_values(survivor, before | incoming)
    mixed = False
    join = True
    for name in DEFAULTS:
        now, was, got = _of(after, name), _of(before, name), _of(incoming, name)
        if name == VERIFIED_USING_FIELD:
            mixed |= _applies(survivor, name) and not now == was == got
            continue
        mixed |= now != was and not (now == got and name in theirs)
        join &= now <= got
    return mixed, join


@dataclass
class Touched:
    """An element a fold gave values its own run did not write (on either
    side): *before*, those a default stood for before the first such fold,
    and *covered*, those a folded element brought from a run whose default
    read whole reached it."""

    element: spdx3.Element
    before: frozenset[Value]
    covered: set[Value] = field(default_factory=set)


@dataclass
class Fragment:
    """What the fragment being merged brought, by object id of its elements."""

    #: Element -> the records reaching it.
    scoped: dict[int, set[str]] = field(default_factory=dict)
    #: ``(object id, field)``: as :attr:`RunReach.covered
    #: <pitloom.assemble.spdx3._run_record_merge.RunReach.covered>`.
    readable: set[tuple[int, str]] = field(default_factory=set)
    #: Its records left with no default of hashes, one left out.
    hashless: set[int] = field(default_factory=set)
    #: Element -> the entries on it that an earlier merge wrote out.
    written: dict[int, set[Value]] = field(default_factory=dict)
    #: Element -> the composed identifiers it holds that those entries are of.
    composed: dict[int, frozenset[Value]] = field(default_factory=dict)
    #: The elements an earlier merge took out of every scope.
    left_before: set[int] = field(default_factory=set)

    def note_written(self, objects: Iterable[object]) -> None:
        """Note the values of those of *objects* with an entry an earlier merge
        wrote out: that entry, too, says that Pitloom composed the value, so
        each is read as one a default stood for."""
        for obj in objects:
            values = composed_values(obj, self.written.get(id(obj), ()))
            if values:
                self.composed[id(obj)] = values
                self.readable |= {(id(obj), name) for name, _ in values}
