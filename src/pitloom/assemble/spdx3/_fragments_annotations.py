# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which Annotations of a merge are one.

A build numbers its Annotations, each kind by itself
(``#Annotation-fields-1``), and two SBOMs of one document id (a project before
and after ``git lfs pull``) may number them differently. So two Annotations of
one id are one only when they are about the same element and their statements
say the same: the same text or JSON, or a ``fields`` statement in both versions
(:func:`~pitloom.assemble.spdx3._fragments_flip.newer_fields_statement`). Else
they are two statements, and both stay, the later under a new id: two claims of
one field too, as on a merged comment.

A fragment with such an id numbers that namespace differently, so an equal
Annotation by the same agents about the same element is then one under any
id of it. In any
other namespace, and about a model of the document itself, it stays: it is
its fragment's own, and goes or stays with that fragment's value
(:mod:`pitloom.assemble.spdx3._fragments_generated`).

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (the caller).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from functools import cached_property
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_classless import (
    classed_statement,
    classless_statement,
)
from pitloom.assemble.spdx3._fragments_equal import same_json
from pitloom.assemble.spdx3._fragments_flip import newer_fields_statement
from pitloom.assemble.spdx3._fragments_hashes import hash_conflict
from pitloom.assemble.spdx3._fragments_props import _signature
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id

__all__ = ["AnnotationsAbout", "lookup_rank"]


def lookup_rank(obj: spdx3.SHACLObject) -> int:
    """When *obj* looks for a survivor: a licence text before the expressions
    that name it by a string, a relationship after the elements it names,
    another relationship included, an Annotation after its subject, which may be
    a relationship or another Annotation."""
    if not isinstance(obj, spdx3.Annotation):
        if not isinstance(obj, spdx3.Relationship):
            return -isinstance(obj, spdx3.simplelicensing_SimpleLicensingText)
        ends = (obj.from_, *obj.to)
        return 1 + any(isinstance(end, spdx3.Relationship) for end in ends)
    rank, subject, met = 3, obj.subject, {id(obj)}
    while isinstance(subject, spdx3.Annotation) and id(subject) not in met:
        met.add(id(subject))
        rank, subject = rank + 1, subject.subject
    return rank


def _says_the_same(held: spdx3.Annotation, obj: spdx3.Annotation) -> bool:
    """Whether the statements of two Annotations of one id say the same (see
    the module); one with no statement says nothing else."""
    first, second = held.statement, obj.statement
    if not first or not second or first == second:
        return True
    return (
        same_json(first, second)
        or newer_fields_statement(first, second) is not None
        or classed_statement(first, second) is not None
    )


def _key(
    annotation: spdx3.Annotation, surviving: Callable[[str | None], str | None]
) -> tuple[Any, ...]:
    """What tells *annotation* from another whatever its id: its namespace,
    its subject, who states it (each by its *surviving* id) and all it
    states."""
    agents = getattr(annotation.creationInfo, "createdBy", None) or ()
    return (
        str(annotation.spdxId).partition("#")[0],
        surviving(_endpoint_id(annotation.subject)),
        frozenset(surviving(_endpoint_id(agent)) for agent in agents),
        *(
            part
            for part in _signature(annotation)
            if part[0] not in ("subject", "statement")
        ),
        classless_statement(annotation.statement or ""),
    )


def _annotations(objects: Iterable[spdx3.SHACLObject]) -> list[spdx3.Annotation]:
    """The Annotations of *objects*, in id order."""
    found = [o for o in objects if isinstance(o, spdx3.Annotation)]
    return sorted(found, key=lambda a: str(a.spdxId))


# pylint: disable-next=too-few-public-methods
class AnnotationsAbout:
    """The Annotations of the merged document as a fragment finds them
    (*held*), and that fragment's own (*fragment*). *own*: the elements
    of the document before any fragment. *id_map*, the surviving id of each
    folded element, and *held_id*, that of an id the document names, are
    read when an Annotation is looked up, after every other element of the
    fragment (:func:`lookup_rank`)."""

    def __init__(
        self,
        held: Iterable[spdx3.SHACLObject],
        fragment: Iterable[spdx3.SHACLObject],
        own: Iterable[spdx3.SHACLObject],
        id_map: Mapping[str, str],
        held_id: Callable[[str], str],
    ) -> None:
        self._own_models = [o for o in own if isinstance(o, spdx3.ai_AIPackage)]
        self._id_map = id_map
        self._held_id = held_id
        self._held = {str(a.spdxId): a for a in _annotations(held)}
        self._fragment = _annotations(fragment)

    def _surviving(self, spdx_id: str | None) -> str | None:
        """The surviving id of the fragment's element *spdx_id*."""
        return self._id_map.get(spdx_id or "", spdx_id)

    def _kept_id(self, end: str | spdx3.Element | None) -> str | None:
        """The id of the element a held Annotation names as *end*."""
        return self._held_id(_endpoint_id(end) or "") or None

    def _of_its_id(self, obj: spdx3.Annotation) -> spdx3.Annotation | None:
        """The held Annotation of *obj*'s id, when the two are one."""
        held = self._held.get(str(obj.spdxId))
        if held is None or hash_conflict(held, obj) is not None:
            return None
        if self._kept_id(held.subject) != self._surviving(_endpoint_id(obj.subject)):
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
        id, by :func:`_key`; of two equal ones, the first by id."""
        # Read here, not before: a fold may have given a model another id.
        own_models = {str(model.spdxId) for model in self._own_models}
        found: dict[tuple[Any, ...], spdx3.Annotation] = {}
        for held in self._held.values():
            if self._kept_id(held.subject) not in own_models:
                found.setdefault(_key(held, self._kept_id), held)
        return found

    def find(self, obj: spdx3.Annotation) -> spdx3.Annotation | None:
        """The held Annotation the fragment's *obj* is (see the module), if
        any."""
        held = self._of_its_id(obj)
        if held is not None:
            return held
        if str(obj.spdxId).partition("#")[0] not in self._renumbered:
            return None
        return self._by_key.get(_key(obj, self._surviving))
