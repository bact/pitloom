# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which Annotations of a merge are one.

A build numbers its Annotations (``#Annotation-1``). Two SBOMs of one
document id (a project before and after ``git lfs pull``) may number them
differently: a fragment holds an id that an Annotation of another element,
or of another kind of statement, holds. In that namespace an id then says
nothing, and an Annotation of the fragment is, by the first that holds:

- the held one that states the same of the same element;
- a held ``fields`` statement about the same element it merges with as one
  (:mod:`pitloom.assemble.spdx3._fragments_fields`,
  :mod:`pitloom.assemble.spdx3._fragments_flip`).

One that finds none is kept, under a new id when another holds its own.
In any other namespace two Annotations are one by id. An equal statement
of another id stays: it is its fragment's own, and goes or stays with that
fragment's value (:mod:`pitloom.assemble.spdx3._fragments_generated`).

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (the caller) and
:mod:`pitloom.assemble.spdx3._fragments_fields` (two ``fields`` statements
as one).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from functools import cached_property
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_fields import united_fields
from pitloom.assemble.spdx3._fragments_flip import newer_fields_statement
from pitloom.assemble.spdx3._fragments_hashes import hash_conflict
from pitloom.assemble.spdx3._fragments_props import _signature
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.core.internal_error import reraise_internal

__all__ = ["AnnotationsAbout", "lookup_rank"]


def lookup_rank(obj: spdx3.SHACLObject) -> int:
    """When *obj* looks for a survivor: a relationship after the elements it
    names, an Annotation after its subject, which may be a relationship."""
    if isinstance(obj, spdx3.Annotation):
        return 2
    return int(isinstance(obj, spdx3.Relationship))


def _content(annotation: spdx3.Annotation) -> tuple[Any, ...]:
    """What *annotation* states, its subject and its id aside."""
    return tuple(p for p in _signature(annotation) if p[0] != "subject")


def _namespace(element: spdx3.Element) -> str:
    return str(element.spdxId).partition("#")[0]


def _kind(annotation: spdx3.Annotation) -> str | None:
    """What kind of statement *annotation* holds: the schema of a JSON one,
    its version aside; ``None`` for any other."""
    try:
        statement = json.loads(annotation.statement or "")
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    schema = statement.get("schema") if isinstance(statement, dict) else None
    return schema.rpartition("/")[0] if isinstance(schema, str) else None


def _is_one_statement(held: spdx3.Annotation, obj: spdx3.Annotation) -> bool:
    """Whether the statements of two Annotations about one element are
    ``fields`` statements that merge as one, losing no entry in silence."""
    first, second = held.statement or "", obj.statement or ""
    return (
        united_fields(first, second) is not None
        or newer_fields_statement(first, second) is not None
    )


def _annotations(objects: Iterable[spdx3.SHACLObject]) -> list[spdx3.Annotation]:
    """The Annotations of *objects*, in id order."""
    found = [o for o in objects if isinstance(o, spdx3.Annotation)]
    return sorted(found, key=lambda a: str(a.spdxId))


class AnnotationsAbout:
    """The Annotations of the merged document as a fragment finds them, and
    that fragment's own; *id_map* is read when an Annotation is looked up,
    after every other element of the fragment (:func:`lookup_rank`): the
    surviving id of each folded element."""

    def __init__(
        self,
        held: Iterable[spdx3.SHACLObject],
        fragment: Iterable[spdx3.SHACLObject],
        id_map: Mapping[str, str],
    ) -> None:
        self._id_map = id_map
        self._held = {str(a.spdxId): a for a in _annotations(held)}
        self._fragment = _annotations(fragment)

    def _subject(self, obj: spdx3.Annotation) -> str | None:
        """The surviving id of the element the fragment's *obj* is about."""
        subject = _endpoint_id(obj.subject)
        return self._id_map.get(subject or "", subject)

    @cached_property
    def _renumbered(self) -> frozenset[str]:
        """The namespaces the fragment numbers differently: an id of it is
        held by an Annotation of another element or another kind."""
        return frozenset(
            _namespace(obj)
            for obj in self._fragment
            if (held := self._held.get(str(obj.spdxId))) is not None
            and (
                _endpoint_id(held.subject) != self._subject(obj)
                or _kind(held) != _kind(obj)
            )
        )

    @cached_property
    def _about(self) -> dict[tuple[str, str | None], list[spdx3.Annotation]]:
        """The held Annotations by namespace and subject, in id order."""
        about: dict[tuple[str, str | None], list[spdx3.Annotation]] = {}
        for held in self._held.values():
            key = (_namespace(held), _endpoint_id(held.subject))
            about.setdefault(key, []).append(held)
        return about

    def find(self, obj: spdx3.Annotation) -> spdx3.Annotation | None:
        """The held Annotation the fragment's *obj* is (see the module), if
        any; never one with a conflicting digest
        (:func:`~pitloom.assemble.spdx3._fragments_hashes.hash_conflict`)."""
        namespace, same_id = _namespace(obj), self._held.get(str(obj.spdxId))
        about = [
            held
            for held in self._about.get((namespace, self._subject(obj)), ())
            if hash_conflict(held, obj) is None
        ]
        about.sort(key=lambda held: held is not same_id)  # its own id first
        if namespace not in self._renumbered:
            return about[0] if about and about[0] is same_id else None
        content = _content(obj)
        equal = (held for held in about if _content(held) == content)
        one = (held for held in about if _is_one_statement(held, obj))
        return next(equal, None) or next(one, None)
