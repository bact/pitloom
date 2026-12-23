# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which Annotations of a merge are one.

A build numbers its Annotations (``#Annotation-1``), and two SBOMs of one
document id (a project before and after ``git lfs pull``) may number them
differently. So two Annotations of one id are one only when they are about
the same element and their statements say the same: the same text or JSON,
or a ``fields`` statement in both versions
(:func:`~pitloom.assemble.spdx3._fragments_flip.newer_fields_statement`).
Else they are two statements, and both stay, the later under a new id: two
claims of one field too, as on a merged comment.

A fragment with such an id numbers that namespace differently, so an equal
Annotation about the same element is then one under any id of it. In any
other namespace, and about a model of the document itself, it stays: it is
its fragment's own, and goes or stays with that fragment's value
(:mod:`pitloom.assemble.spdx3._fragments_generated`).

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (the caller).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from functools import cached_property
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_equal import same_json
from pitloom.assemble.spdx3._fragments_flip import newer_fields_statement
from pitloom.assemble.spdx3._fragments_hashes import hash_conflict
from pitloom.assemble.spdx3._fragments_props import _signature
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id

__all__ = ["AnnotationsAbout", "lookup_rank"]


def lookup_rank(obj: spdx3.SHACLObject) -> int:
    """When *obj* looks for a survivor: a relationship after the elements it
    names, an Annotation after its subject, which may be a relationship."""
    if isinstance(obj, spdx3.Annotation):
        return 2
    return int(isinstance(obj, spdx3.Relationship))


def _says_the_same(held: spdx3.Annotation, obj: spdx3.Annotation) -> bool:
    """Whether the statements of two Annotations of one id say the same (see
    the module); one with no statement says nothing else."""
    first, second = held.statement, obj.statement
    if not first or not second or first == second:
        return True
    return same_json(first, second) or newer_fields_statement(first, second) is not None


def _annotations(objects: Iterable[spdx3.SHACLObject]) -> list[spdx3.Annotation]:
    """The Annotations of *objects*, in id order."""
    found = [o for o in objects if isinstance(o, spdx3.Annotation)]
    return sorted(found, key=lambda a: str(a.spdxId))


class AnnotationsAbout:
    """The Annotations of the merged document as a fragment finds them
    (*held*), and that fragment's own (*fragment*). *own*: the elements
    of the document before any fragment. *id_map*, the surviving id of each folded
    element, is read when an Annotation is looked up, after every other
    element of the fragment (:func:`lookup_rank`)."""

    def __init__(
        self,
        held: Iterable[spdx3.SHACLObject],
        fragment: Iterable[spdx3.SHACLObject],
        own: Iterable[spdx3.SHACLObject],
        id_map: Mapping[str, str],
    ) -> None:
        self._own_models = {
            str(o.spdxId) for o in own if isinstance(o, spdx3.ai_AIPackage)
        }
        self._id_map = id_map
        self._held = {str(a.spdxId): a for a in _annotations(held)}
        self._fragment = _annotations(fragment)

    def _key(self, annotation: spdx3.Annotation) -> tuple[Any, ...]:
        """What tells *annotation* from another whatever its id: its
        namespace, its subject's surviving id and all it states."""
        subject = _endpoint_id(annotation.subject)
        return (
            str(annotation.spdxId).partition("#")[0],
            self._id_map.get(subject or "", subject),
            *(part for part in _signature(annotation) if part[0] != "subject"),
        )

    def _of_its_id(self, obj: spdx3.Annotation) -> spdx3.Annotation | None:
        """The held Annotation of *obj*'s id, when the two are one."""
        held = self._held.get(str(obj.spdxId))
        if held is None or hash_conflict(held, obj) is not None:
            return None
        subject = _endpoint_id(obj.subject)
        if _endpoint_id(held.subject) != self._id_map.get(subject or "", subject):
            return None
        return held if _says_the_same(held, obj) else None

    @cached_property
    def _renumbered(self) -> frozenset[str]:
        """The namespaces the fragment numbers differently: an id of it is
        held by another statement."""
        return frozenset(
            str(obj.spdxId).partition("#")[0]
            for obj in self._fragment
            if str(obj.spdxId) in self._held and self._of_its_id(obj) is None
        )

    @cached_property
    def _by_key(self) -> dict[tuple[Any, ...], spdx3.Annotation]:
        """The held Annotations that may be one with an equal one of another
        id, by :meth:`_key`; of two equal ones, the first by id."""
        found: dict[tuple[Any, ...], spdx3.Annotation] = {}
        for held in self._held.values():
            if _endpoint_id(held.subject) not in self._own_models:
                found.setdefault(self._key(held), held)
        return found

    def find(self, obj: spdx3.Annotation) -> spdx3.Annotation | None:
        """The held Annotation the fragment's *obj* is (see the module), if
        any."""
        held = self._of_its_id(obj)
        if held is not None:
            return held
        if str(obj.spdxId).partition("#")[0] not in self._renumbered:
            return None
        return self._by_key.get(self._key(obj))
