# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Pitloom's conflict records of a licence, through a merge.

A record says which licence elements stand (``ref``) and why nothing is
concluded (``no_conclusion``). A licence element that folds into another
takes its ``ref`` along, by the id map of the merge
(:meth:`LicenceRecords.point`), and a record of a package that has a
concluded licence once merged gives no reason for having none
(:meth:`LicenceRecords.settle`), whoever concluded it. A record of another
author stays as it is.

See also: :mod:`pitloom.assemble.spdx3._license_record` (the record as
written), :mod:`pitloom.assemble.spdx3._fragments_concluded` (a conclusion
replaced) and :mod:`pitloom.assemble.spdx3._fragments_unify` (the caller).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._license_record import licence_statement
from pitloom.core import claim as cm
from pitloom.core.annotation_id import annotation_id_prefix
from pitloom.core.canonical_json import canonical_json

__all__ = ["LicenceRecords"]

#: The Tool a Pitloom SBOM is created with.
_TOOL = "Pitloom"


def _has_our_id(note: spdx3.Annotation) -> bool:
    local = str(note.spdxId).rpartition("#")[2]
    return local.startswith(f"{annotation_id_prefix(cm.CONFLICT_KIND)}-")


def _is_ours(note: spdx3.Annotation, by_id: Mapping[str, spdx3.SHACLObject]) -> bool:
    """Whether Pitloom wrote *note*, a conflict record: by its id, or, when
    a merge gave it another, by the Tool it was created with. *by_id*: the
    elements of its document."""
    tools = getattr(note.creationInfo, "createdUsing", None) or ()
    held = (by_id.get(str(_endpoint_id(tool))) for tool in tools)
    return _has_our_id(note) or any(getattr(t, "name", None) == _TOOL for t in held)


def _noted(
    objects: Iterable[spdx3.SHACLObject],
) -> list[tuple[spdx3.Annotation, dict[str, Any]]]:
    """Each conflict record of a licence among *objects* that Pitloom wrote,
    with its statement."""
    held = list(objects)
    found = [
        (one, said)
        for one in held
        if isinstance(one, spdx3.Annotation)
        and (said := licence_statement(one.statement)) is not None
    ]
    if not found:
        return []
    by_id = {str(getattr(o, "spdxId", None)): o for o in held}
    return [(one, said) for one, said in found if _is_ours(one, by_id)]


def _follow(records: Iterable[spdx3.Annotation], id_map: Mapping[str, str]) -> None:
    """Have each of *records*, Pitloom's, name the licence elements by the
    ids of *id_map* (the id of a fragment's element: the one it has once
    merged)."""
    for note in records:
        said = licence_statement(note.statement) or {"candidate": []}
        moved = [one for one in said["candidate"] if one.get("ref") in id_map]
        for one in moved:
            one["ref"] = id_map[one["ref"]]
        if moved:
            note.statement = canonical_json(said)


class LicenceRecords:
    """Pitloom's conflict records of a licence in each document of a merge."""

    def __init__(self) -> None:
        self._ours: dict[int, spdx3.Annotation] = {}
        #: The id map of the open fragment, and the new id of each element of
        #: it that a held one's id was renamed for.
        self._id_map: Mapping[str, str] = {}
        self._renamed: dict[str, str] = {}

    def open_document(self, objects: Iterable[spdx3.SHACLObject]) -> None:
        """Note the records of *objects*, one document's as read."""
        self._ours.update((id(note), note) for note, _ in _noted(objects))

    def is_ours(self, obj: spdx3.SHACLObject) -> bool:
        """Whether *obj* is one of them."""
        return id(obj) in self._ours

    def open_fragment(self, id_map: Mapping[str, str]) -> None:
        """Start a fragment; *id_map*, filled as its elements fold: the id of
        each -> that of the one kept."""
        self._id_map, self._renamed = id_map, {}

    def renamed(self, old: str, new: str) -> None:
        """An element of the open fragment, *old* there, is kept as *new*."""
        self._renamed[old] = new

    def point(self, obj: spdx3.SHACLObject) -> None:
        """Have *obj*, when it is one of them in the open fragment, name the
        licences kept. Call it after every licence of the fragment."""
        if self.is_ours(obj):
            _follow([self._ours[id(obj)]], {**self._renamed, **self._id_map})

    def follow(self, gone: Mapping[str, str]) -> None:
        """Have each of them, held in the merged document, name the licence
        kept for an id that a later fragment dropped (*gone*)."""
        if gone:
            _follow(self._ours.values(), gone)

    def settle(
        self, objects: Iterable[spdx3.SHACLObject], concluded: Iterable[str]
    ) -> set[spdx3.SHACLObject]:
        """Take ``no_conclusion`` out of the record of each element of
        *concluded*, the ids of those with a concluded licence in the merged
        *objects*. Returns the records that then say what another of the same
        element does, for the caller to remove."""
        subjects, again = set(concluded), set[spdx3.SHACLObject]()
        met: set[tuple[str, str]] = set()
        notes = [n for n in objects if isinstance(n, spdx3.Annotation)]
        ours = [note for note in notes if self.is_ours(note)]
        for note in sorted(ours, key=lambda n: (not _has_our_id(n), str(n.spdxId))):
            subject = str(_endpoint_id(note.subject))
            said = licence_statement(note.statement)
            if subject not in subjects or said is None:
                continue
            if said.pop("no_conclusion", None) is not None:
                note.statement = canonical_json(said)
            key = subject, str(note.statement)
            if key in met:
                again.add(note)
            met.add(key)
        return again
