# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models an enrichment fragment states of a model of another
document, joined in a merge to those that document holds.

A fragment that states ``descendantOf`` from a model it does not hold
(``loom enrich``'s, :mod:`pitloom.assemble.spdx3._ai_base_model_amend`)
names the base model by a stub under an id of its own. The merge looks for
that base model only among those the model's own document relates it to, by
the identity every route compares a base model by
(:mod:`pitloom.assemble.spdx3._ai_base_model_identity`): never another
model's base. When exactly one is it, the stub goes and every reference to
it names that package, which is left as it is; the relationships then
restate the document's and join them
(:mod:`pitloom.assemble.spdx3._fragments_relationships`). When none is (a
base model only the fragment states, another document), or several, the stub
and its relationships stay: a true statement of its own.

See also: :mod:`pitloom.assemble.spdx3.fragments` (the merge).
"""

from __future__ import annotations

import logging
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._ai_base_model_identity import (
    names_base,
    stub_identity,
)
from pitloom.assemble.spdx3._fragments_props import _class_properties
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._fragments_unify import rewrite_references
from pitloom.core.base_model_display import BaseIdentity, same_base
from pitloom.core.base_model_key import name_keys
from pitloom.core.model_stub import is_base_model_stub
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.messages.fragment_merges import say_relationship_both_kept

__all__ = ["join_base_stubs"]

log = logging.getLogger(__name__)


def _references(obj: Any) -> set[str]:
    """The strings *obj*, its element references rewritten as ids
    (:func:`~pitloom.assemble.spdx3._fragments_unify.rewrite_references`),
    and its nested objects hold."""
    found: set[str] = set()
    for pyname in _class_properties(obj):
        value = getattr(obj, pyname, None)
        items = list(value) if isinstance(value, spdx3.ListProxy) else [value]
        for item in items:
            if isinstance(item, spdx3.SHACLObject):
                found |= _references(item)
            elif isinstance(item, str):
                found.add(item)
    return found


def join_base_stubs(
    exporter: Spdx3JsonExporter, stated: list[spdx3.Relationship]
) -> dict[str, str]:
    """Join each stub that *stated*, the ``descendantOf`` relationships of
    fragments of a model they do not hold
    (:func:`~pitloom.assemble.spdx3._fragments_refs.lineage_of_others`),
    name to the package it stands for in *exporter*'s merged document (see
    the module); return each joined stub's id mapped to that package's."""
    merged = _Merged(exporter, stated)
    id_map: dict[str, str] = {}
    for stub_id in sorted(merged.naming):
        target = merged.target(stub_id)
        if target is not None:
            id_map[stub_id] = target
            log.debug("Base model %s is %s; joined.", stub_id, target)
    if id_map:
        _drop(exporter, id_map)
    return id_map


# pylint: disable-next=too-few-public-methods
class _Merged:
    """The ``descendantOf`` relationships of a merged document: those
    fragments *stated* of a model they do not hold, by the package each
    names (*naming*), and every other, by its model (*own*)."""

    def __init__(
        self, exporter: Spdx3JsonExporter, stated: list[spdx3.Relationship]
    ) -> None:
        self._set = exporter.object_set
        noted = {id(rel) for rel in stated}
        self._identities: dict[str, BaseIdentity] = {}
        self.naming: dict[str, list[spdx3.Relationship]] = {}
        self.own: dict[str, dict[str, spdx3.Relationship]] = {}
        for rel in self._set.objects:
            if (
                not isinstance(rel, spdx3.Relationship)
                or rel.relationshipType != spdx3.RelationshipType.descendantOf
            ):
                continue
            of = self.own.setdefault(str(_endpoint_id(rel.from_)), {})
            for to_id in (str(_endpoint_id(to)) for to in rel.to):
                if id(rel) in noted:
                    self.naming.setdefault(to_id, []).append(rel)
                else:
                    of[to_id] = rel

    def target(self, stub_id: str) -> str | None:
        """The one package that is the base model of the stub *stub_id* for
        each model said to descend from it; ``None`` when there is none, or
        several (one ``INFO:``)."""
        stub = self._set.find_by_id(stub_id)
        if not isinstance(stub, spdx3.ai_AIPackage) or not is_base_model_stub(stub):
            return None
        found: set[str] = set()
        for rel in self.naming[stub_id]:
            own = self.own[str(_endpoint_id(rel.from_))]
            if stub_id in own:
                return None  # the model's document holds the stub itself
            same = [to_id for to_id in sorted(own) if self._is(to_id, stub)]
            if len(same) > 1:
                say_relationship_both_kept(
                    log,
                    spdx_id=require_spdx_id(own[same[0]]),
                    other_id=require_spdx_id(rel),
                    prop="to",
                    merge=True,
                )
            found.add(same[0] if len(same) == 1 else "")
        return found.pop() or None if len(found) == 1 else None

    def _is(self, spdx_id: str, stub: spdx3.ai_AIPackage) -> bool:
        """Whether the element *spdx_id* is the base model *stub* stands
        for: a stub of the same identity
        (:func:`~pitloom.core.base_model_display.same_base`), or a model the
        document describes, by the rule its document related it by
        (:func:`~pitloom.assemble.spdx3._ai_base_model_identity.names_base`)."""
        package = self._set.find_by_id(spdx_id)
        if not isinstance(package, spdx3.ai_AIPackage):
            return False
        identity = self._identity(stub)
        if is_base_model_stub(package):
            return same_base(self._identity(package), identity)
        return names_base(package, name_keys(str(stub.name)), identity)

    def _identity(self, stub: spdx3.ai_AIPackage) -> BaseIdentity:
        """The identity of the base model *stub* stands for, its
        organisation the first of its ``originatedBy``; made once."""
        stub_id = require_spdx_id(stub)
        if stub_id not in self._identities:
            agents = (
                self._set.find_by_id(str(_endpoint_id(a))) for a in stub.originatedBy
            )
            names = [str(a.name) for a in agents if isinstance(a, spdx3.Agent)]
            self._identities[stub_id] = stub_identity(stub, names)
        return self._identities[stub_id]


def _drop(exporter: Spdx3JsonExporter, id_map: dict[str, str]) -> None:
    """Take the stubs of *id_map* out of *exporter*'s document, and each
    organisation only they name, and point every reference at the package
    each stands for."""
    objects = exporter.object_set.objects
    agents: set[str] = set()
    packages = [o for o in objects if isinstance(o, spdx3.ai_AIPackage)]
    for stub in packages:
        if stub.spdxId in id_map:
            agents |= {str(_endpoint_id(agent)) for agent in stub.originatedBy}
            objects.remove(stub)
    rewrite_references(objects, id_map)
    if agents:
        used: set[str] = set()
        for obj in objects:
            used |= _references(obj) - {str(getattr(obj, "spdxId", None))}
        for obj in [o for o in objects if getattr(o, "spdxId", "") in agents - used]:
            objects.remove(obj)
    exporter.object_set.create_index()
