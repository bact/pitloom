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
its references name that model, unless the stub states a fact the model's
package does not (:meth:`_Bases.lacks`). When none is, or several, the stub
and its relationships stay: a true statement of its own.

This comes before any element is merged: a merged SBOM may hold a
relationship of the fragment's id already, joined, and one id folds first.

See also: :mod:`pitloom.assemble.spdx3.fragments` (the merge).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, TypeGuard, cast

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
from pitloom.assemble.spdx3._fragments_unify import rewrite_references
from pitloom.core.base_model_display import BaseIdentity, same_base
from pitloom.core.base_model_key import name_keys
from pitloom.core.model_stub import (
    BASE_MODEL_REF_COMMENT,
    STUB_COMMENTS,
    is_base_model_stub,
)
from pitloom.export.spdx3_json import require_spdx_id
from pitloom.messages.fragment_merges import say_relationship_both_kept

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
    fragment's stub of it is joined to it."""
    sets = [held, *fragments]
    bases = _Bases(sets)
    joined: dict[str, str] = {}
    for part in fragments:
        naming = _lineage(part, held=False)
        targets = {stub: bases.target(part, stub, naming) for stub in sorted(naming)}
        id_map: dict[str, str] = {}
        for stub_id, target in targets.items():
            if target is not None and part.find_by_id(target) is None:
                _join(part, stub_id, bases.copies(target))
                part.create_index()  # the next stub is not to take that id
                id_map[stub_id] = target
                log.debug("Base model %s is %s; joined.", stub_id, target)
        for stub_id, rels in naming.items():
            for rel in rels:
                bases.add(rel, id_map.get(stub_id, stub_id))
        if id_map:
            rewrite_references(part.objects, id_map)
            joined.update(id_map)
    gone = {k: v for k, v in joined.items() if not any(s.find_by_id(k) for s in sets)}
    for part in fragments if gone else ():
        rewrite_references(part.objects, gone)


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
        stub_id: str,
        naming: dict[str, list[spdx3.Relationship]],
    ) -> str | None:
        """The one package that is the base model of the stub *stub_id* of
        *part* for each model *naming* says descends from it; ``None`` when
        there is none, or several, or it is a described model that lacks a
        fact of the stub's (one ``INFO:`` for either)."""
        stub = part.find_by_id(stub_id)
        if not isinstance(stub, spdx3.ai_AIPackage) or not is_base_model_stub(stub):
            return None
        found: set[str | None] = set()
        for rel in naming[stub_id]:
            own = self._own.get(str(_endpoint_id(rel.from_)), {})
            if stub_id in own:
                return None  # stated already: one id, one element
            same = [to_id for to_id in sorted(own) if self._is(to_id, part, stub)]
            one = same[0] if len(same) == 1 else None
            if len(same) > 1 or (one is not None and self.lacks(one, part, stub)):
                one = None
                say_relationship_both_kept(
                    log,
                    spdx_id=own[same[0]],
                    other_id=require_spdx_id(rel),
                    prop="to",
                    merge=True,
                )
            found.add(one)
        return found.pop() if len(found) == 1 else None

    def _is(self, spdx_id: str, part: _Set, stub: spdx3.ai_AIPackage) -> bool:
        """Whether the element *spdx_id* is the base model *stub* of *part*
        stands for: a stub of the same identity
        (:func:`~pitloom.core.base_model_display.same_base`), or a model a
        document describes, by the rule its document related it by
        (:func:`~pitloom.assemble.spdx3._ai_base_model_identity.names_base`)."""
        identity = _identity(part, stub)
        return any(
            same_base(_identity(home, package), identity)
            if is_base_model_stub(package)
            else names_base(package, name_keys(str(stub.name)), identity)
            for home, package in self.copies(spdx_id)
        )

    def lacks(self, spdx_id: str, part: _Set, stub: spdx3.ai_AIPackage) -> bool:
        """Whether the package *spdx_id* is a described model that does not
        state each fact the *stub* of *part* does: a version, a text, an
        organisation or other value, all but the name and the locator that
        name the base model."""
        copies = self.copies(spdx_id)
        if all(is_base_model_stub(package) for _, package in copies):
            return False
        held = set().union(*(_facts(home, package) for home, package in copies))
        return not _facts(part, stub) <= held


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


def _join(
    part: _Set,
    stub_id: str,
    copies: list[tuple[_Set, spdx3.ai_AIPackage]],
) -> None:
    """Make the stub *stub_id* of *part* the package of *copies*: gone when
    a document describes that model; else under that stub's id and name,
    with its marks (a stub still, for the next fragment), so that only what
    the stub says of the base model is folded into it, not another spelling
    of which model it is."""
    # The fragment holds it: _Bases.target read it.
    stub = cast(spdx3.ai_AIPackage, part.find_by_id(stub_id))
    if not all(is_base_model_stub(package) for _, package in copies):
        part.objects.remove(stub)
        return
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
