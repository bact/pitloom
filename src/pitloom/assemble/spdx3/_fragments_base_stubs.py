# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models an enrichment fragment states of a model of another
document, joined before a merge to those that document holds.

A fragment that states ``descendantOf`` from a model it does not hold
(``loom enrich``'s, :mod:`pitloom.assemble.spdx3._ai_base_model_amend`)
names the base model by a stub under an id of its own. The merge looks for
that base model only among those the documents that hold the model relate it
to, by the identity every route compares a base model by
(:mod:`pitloom.assemble.spdx3._ai_base_model_identity`): never another
model's base. When exactly one is it, the two are one element: a stub takes
that stub's id, so the merge folds it as any element stated twice; a model
the document describes is never written on, so the fragment's stub goes and
its references name that model, unless the stub states another value of a
property the model's package states. When none is, or several, the stub and
its relationships stay: a true statement of its own.

This comes before any element is merged: a merged SBOM may hold a
relationship of the fragment's id already, joined, and one id folds first.

See also: :mod:`pitloom.assemble.spdx3.fragments` (the merge).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, TypeGuard

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model_identity import (
    names_base,
    stub_identity,
)
from pitloom.assemble.spdx3._fragments_props import (
    _SKIP_MERGE_PROPS,
    _class_properties,
    _is_empty,
    _normalize_value,
    _signature,
)
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._fragments_rewrite import rewrite_references
from pitloom.assemble.spdx3._fragments_same_name import drop_unsettled_lineage
from pitloom.core.base_model_display import BaseIdentity, same_base
from pitloom.core.base_model_key import name_keys
from pitloom.core.model_stub import (
    BASE_MODEL_REF_COMMENT,
    STUB_COMMENTS,
    is_base_model_stub,
)
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.messages import emit
from pitloom.messages.fragment_merges import say_relationship_both_kept
from pitloom.messages.model_fields_unrecordable import (
    BASE_FACTS_NOT_RECORDED_LINE,
    FIELD_NOT_RECORDABLE_MERGE,
)

__all__ = ["join_base_stubs"]

log = logging.getLogger(__name__)

if TYPE_CHECKING:
    from typing import TypeAlias

    _Set: TypeAlias = spdx3.SHACLObjectSet


def join_base_stubs(held: _Set, fragments: Sequence[_Set]) -> None:
    """Join, in place, each stub that one of *fragments* names as the base
    model of a model it does not hold to the package it stands for in the
    document *held* or in another of *fragments* (see the module). A base
    model joined to none is one of the model's from then on: a later
    fragment's stub of it is joined to it.

    The stubs spelt as their package go first, then the others, one that
    states more before one that states less: whatever the order of
    *fragments*, the same are joined."""
    drop_unsettled_lineage(held, fragments)
    bases = _Bases([held, *fragments])
    maps: list[dict[str, str]] = [{} for _ in fragments]
    stubs = [
        (part, stub, rels, own)
        for part, own in zip(fragments, maps, strict=True)
        for stub_id, rels in _lineage(part, held=False).items()
        if isinstance(stub := part.find_by_id(stub_id), spdx3.ai_AIPackage)
        and is_base_model_stub(stub)
    ]
    stubs.sort(key=lambda item: _statement_order(item[0], item[1]))
    left_out: dict[str, set[str]] = {}
    for exact in (True, False):
        for part, stub, rels, own in stubs:
            stub_id = require_spdx_id(stub)
            if stub_id in {*own, *own.values()}:
                continue  # joined as spelt
            target = bases.target(part, stub, rels, exact=exact)
            if target is not None and part.find_by_id(target) is None:
                own[stub_id] = target
                more = _join(part, stub, bases.copies(target))
                left_out.setdefault(target, set()).update(more)
                part.create_index()  # the next stub is not to take that id
                log.debug("Base model %s is %s; joined.", stub_id, target)
            elif exact:
                continue
            for rel in rels:
                bases.add(rel, own.get(stub_id, stub_id))
    _say_left_out(left_out)
    kept = {getattr(o, "spdxId", None) for s in (held, *fragments) for o in s.objects}
    gone = {k: to for own in maps for k, to in own.items() if k not in kept}
    for part, own in zip(fragments, maps, strict=True):
        rewrite_references(part.objects, {**gone, **own}, mapped_only=True)


def _say_left_out(left_out: dict[str, set[str]]) -> None:
    """One ``INFO:`` for each described model of *left_out*, with the
    properties stubs of it state that are not recorded."""
    for spdx_id in sorted(filter(left_out.get, left_out)):
        emit(
            log,
            FIELD_NOT_RECORDABLE_MERGE,
            logging.INFO,
            line=BASE_FACTS_NOT_RECORDED_LINE,
            spdx_id=spdx_id,
            fields=sorted(left_out[spdx_id]),
        )


def _statement_order(part: _Set, stub: spdx3.ai_AIPackage) -> tuple[Any, ...]:
    """Where the *stub* of *part* comes among the stubs of all fragments: by
    what it states, one that states more first."""
    keys, version, made_by, locus = _identity(part, stub)
    facts = (sorted(keys), str(version), str(made_by), sorted(locus or ()))
    less = [version, made_by, locus].count(None)
    return (less, *facts, str(stub.name), str(stub.spdxId))


def _lineage(part: _Set, *, held: bool) -> dict[str, list[spdx3.Relationship]]:
    """The ``descendantOf`` relationships of *part* by the id of each base
    model they name: those from a model it holds (*held*), or those of
    another document's model."""
    found: dict[str, list[spdx3.Relationship]] = {}
    for rel in part.objects:
        if (
            isinstance(rel, spdx3.Relationship)
            and rel.relationshipType == spdx3.RelationshipType.descendantOf
            and (part.find_by_id(str(_endpoint_id(rel.from_))) is not None) == held
        ):
            for to in rel.to:
                found.setdefault(str(_endpoint_id(to)), []).append(rel)
    return {to: sorted(rels, key=require_spdx_id) for to, rels in found.items()}


class _Bases:
    """The base models of each model of the documents *sets*, each with
    the id of a relationship that states it."""

    def __init__(self, sets: Sequence[_Set]) -> None:
        self._sets = sets
        self._own: dict[str, dict[str, str]] = {}
        for part in sets:
            for to_id, rels in _lineage(part, held=True).items():
                for rel in rels:
                    self.add(rel, to_id)
        #: Those of each model that its own document states.
        self._stated = {model: set(own) for model, own in self._own.items()}

    def add(self, rel: spdx3.Relationship, to_id: str) -> None:
        """Note that *rel*'s model descends from *to_id*."""
        own = self._own.setdefault(str(_endpoint_id(rel.from_)), {})
        own.setdefault(to_id, require_spdx_id(rel))

    def copies(self, spdx_id: str) -> list[tuple[_Set, spdx3.ai_AIPackage]]:
        """Each AI package of the id *spdx_id* and the document it is in."""
        found = [(part, part.find_by_id(spdx_id)) for part in self._sets]
        return [(p, o) for p, o in found if isinstance(o, spdx3.ai_AIPackage)]

    def target(
        self,
        part: _Set,
        stub: spdx3.ai_AIPackage,
        rels: list[spdx3.Relationship],
        *,
        exact: bool,
    ) -> str | None:
        """The one package that is the base model of the *stub* of *part* for
        each model that descends from it by *rels*, the closest to it (with
        *exact*, only one spelt as it is); ``None`` when there is none, or
        several, or it is a described model that contradicts the stub (one
        ``INFO:`` for either, not with *exact*)."""
        found: set[str | None] = set()
        for rel in rels:
            model = str(_endpoint_id(rel.from_))
            own = self._own.get(model, {})
            if require_spdx_id(stub) in own:
                return None  # stated already: one id, one element
            ranks = {
                to_id: (rank, to_id not in self._stated.get(model, ()))
                for to_id in sorted(own)
                if (rank := self._rank(to_id, part, stub)) is not None
                and (rank == 0 or not exact)
            }
            same = [to_id for to_id in ranks if ranks[to_id] == min(ranks.values())]
            one = same[0] if len(same) == 1 else None
            if one is not None and self._contradicts(one, part, stub):
                one = None
            if one is None and same and not exact:
                say_relationship_both_kept(
                    log,
                    spdx_id=own[same[0]],
                    other_id=require_spdx_id(rel),
                    prop="to",
                    merge=True,
                )
            found.add(one)
        return found.pop() if len(found) == 1 else None

    def _rank(self, spdx_id: str, part: _Set, stub: spdx3.ai_AIPackage) -> int | None:
        """How close the element *spdx_id* is to the base model the *stub* of
        *part* stands for: 0 spelt as it is, 1 of its identity, 2 of one that
        can be it (:func:`~pitloom.core.base_model_display.same_base`),
        ``None`` when it is another. A model described wherever it is held is
        it by the rule that document related it by
        (:func:`~pitloom.assemble.spdx3._ai_base_model_identity.names_base`)."""
        identity = _identity(part, stub)
        ranks = []
        copies = self.copies(spdx_id)
        stubs = [(h, p) for h, p in copies if is_base_model_stub(p)]
        for home, package in stubs or copies:
            is_it = alike = names_base(package, name_keys(str(stub.name)), identity)
            if is_base_model_stub(package):
                held = _identity(home, package)
                is_it, alike = same_base(held, identity), held == identity
            if not is_it:
                return None
            ranks.append(0 if alike and package.name == stub.name else 2 - alike)
        return min(ranks, default=None)

    def _contradicts(self, spdx_id: str, part: _Set, stub: spdx3.ai_AIPackage) -> bool:
        """Whether the package *spdx_id* is a described model of which the
        *stub* of *part* states another value of a property it states."""
        copies = self.copies(spdx_id)
        if all(is_base_model_stub(package) for _, package in copies):
            return False
        held = _all_facts(copies)
        stated = {prop for prop, _ in held}
        return any(prop in stated for prop, _ in _facts(part, stub) - held)


def _identity(part: _Set, stub: spdx3.ai_AIPackage) -> BaseIdentity:
    """The identity of the base model the *stub* of *part* stands for, its
    organisation the first of its ``originatedBy``."""
    agents = (part.find_by_id(str(_endpoint_id(a))) for a in stub.originatedBy)
    return stub_identity(
        stub, [str(a.name) for a in agents if isinstance(a, spdx3.Agent)]
    )


def _facts(part: _Set, package: spdx3.ai_AIPackage) -> set[tuple[str, Any]]:
    """What *package* of *part* states, each value with its property, but
    its name and the marks of a stub."""
    facts: set[tuple[str, Any]] = set()
    for prop in _class_properties(package):
        value = getattr(package, prop, None)
        if prop in _SKIP_MERGE_PROPS or prop == "name" or _is_empty(value):
            continue
        items = value if isinstance(value, spdx3.ListProxy) else [value]
        facts |= {(prop, _said(part, item)) for item in items if not _is_mark(item)}
    return facts


def _said(part: _Set, item: Any) -> Any:
    """The value *item* of an element of *part*, comparable: an element it
    names (an organisation) by that element's content, whatever its id."""
    named = isinstance(item, (str, spdx3.Element))
    element = part.find_by_id(str(_endpoint_id(item))) if named else None
    return _normalize_value(item) if element is None else _signature(element)


def _is_mark(item: Any) -> bool:
    """Whether *item* only marks a stub: its comment, or its locator."""
    return (isinstance(item, str) and item in STUB_COMMENTS) or _is_locator(item)


def _is_locator(item: Any) -> TypeGuard[spdx3.ExternalRef]:
    """Whether *item* is the reference a stub points at its base model by."""
    return (
        isinstance(item, spdx3.ExternalRef) and item.comment == BASE_MODEL_REF_COMMENT
    )


def _all_facts(
    copies: list[tuple[_Set, spdx3.ai_AIPackage]],
) -> set[tuple[str, Any]]:
    """What any of *copies* of one package states (:func:`_facts`)."""
    return set().union(*(_facts(home, package) for home, package in copies))


def _join(
    part: _Set, stub: spdx3.ai_AIPackage, copies: list[tuple[_Set, spdx3.ai_AIPackage]]
) -> set[str]:
    """Make the *stub* of *part* the package of *copies*, and return the
    properties it states that are recorded nowhere: gone when a document
    describes that model; else none, under that stub's id and name, with its
    marks (a stub still, for the next fragment), so that only what the stub
    says of the base model is folded into it, not another spelling of which
    model it is."""
    if not all(is_base_model_stub(package) for _, package in copies):
        part.objects.remove(stub)
        return {prop for prop, _ in _facts(part, stub) - _all_facts(copies)}
    held = copies[0][1]
    stub.spdxId, stub.name = held.spdxId, held.name
    pages = [
        spdx3.ExternalRef(
            comment=ref.comment,
            externalRefType=ref.externalRefType,
            locator=list(ref.locator),
        )
        for ref in held.externalRef
        if _is_locator(ref)
    ]
    if pages:
        others = [ref for ref in stub.externalRef if not _is_locator(ref)]
        stub.externalRef = [*others, *pages]
    if stub.comment in STUB_COMMENTS:
        del stub.comment
        if held.comment in STUB_COMMENTS:
            stub.comment = held.comment
    return set()
