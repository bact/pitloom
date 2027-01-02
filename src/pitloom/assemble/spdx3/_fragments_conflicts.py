# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``conflict/1`` records a merge makes: one for each field of an element
that two documents of the merge state differently.

The merge settles the value (:mod:`pitloom.assemble.spdx3._fragments_props`,
with its ``fragment-conflict`` line) and tells :class:`MergeConflicts` of each
difference; the records are written once every fragment is folded, from the
values the elements then hold. A candidate names the ``fragment`` it came
from; one of the document merged into names none.

An element has one such record for a field, however often its SBOM is merged,
in whatever order: a record a fragment brought (known by a candidate's
``fragment``) stays as it is while the merge learns nothing new, else the
candidates of every such record and those of this merge are joined in one. A
record a build made (two sources of one project) is never read or changed.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (the caller),
:mod:`pitloom.assemble.spdx3._fragments_stated` (a candidate) and
:mod:`pitloom.assemble.spdx3._document_conflicts` (a build's records).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from itertools import count
from typing import Any, NamedTuple, cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom._log_text import loggable
from pitloom.assemble.spdx3._fragments_candidates import Candidates
from pitloom.assemble.spdx3._fragments_ids import mint_extra_id
from pitloom.assemble.spdx3._fragments_model_names import remove_annotations
from pitloom.assemble.spdx3._fragments_props import _is_empty
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id
from pitloom.assemble.spdx3._fragments_renamed import RenamedIds
from pitloom.assemble.spdx3._fragments_rewrite import rewrite_references
from pitloom.assemble.spdx3._fragments_stated import (
    Stated,
    candidate_of,
    entries_of,
    field_of,
    is_claimed,
    merge_made,
    named_fragment,
    property_of,
    value_of,
)
from pitloom.assemble.spdx3.provenance import (
    build_conflict_record_annotation,
)
from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import kept_record
from pitloom.core.annotation_id import annotation_id_prefix
from pitloom.core.claim.conflict import ordered_conflict
from pitloom.export._spdx3_credentials import REFERENCE_FIELDS
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

__all__ = ["MergeConflicts", "PropertyFold"]

log = logging.getLogger(__name__)


class _Held(NamedTuple):
    """A merge-made *record* an *annotation* of the merged document holds."""

    annotation: spdx3.Annotation
    record: cm.ConflictRecord


@dataclass
class _Difference:
    """A property (or its entry *key*) of *element* that two documents state
    differently: the *candidates* met, in the order met."""

    element: spdx3.Element
    pyname: str
    key: str | None
    candidates: list[cm.Candidate] = field(default_factory=list)


@dataclass(frozen=True)
class PropertyFold:
    """One fold of an element of a fragment (*stated*) into *element*, for
    the property merge to say what it does."""

    conflicts: MergeConflicts
    element: spdx3.Element
    stated: Stated

    def filled(self, pyname: str, key: str | None = None) -> None:
        """The element took the fragment's value of *pyname* (its *key*)."""
        self.conflicts.givers[id(self.element), pyname, key] = self.stated

    def differs(
        self, pyname: str, kept: Any, dropped: Any, key: str | None = None
    ) -> None:
        """The element kept *kept* over the fragment's *dropped*."""
        self.conflicts.differs(self, (pyname, key), kept, dropped)


class MergeConflicts:
    """The differences of a merge and the records of them. *ties*: the
    fragments are a directory's (``loom merge``), so that nothing but the
    order of their names puts one before another."""

    def __init__(self, base: Iterable[spdx3.SHACLObject], *, ties: bool) -> None:
        self._ties = ties
        objects = tuple(base)
        self._base = _annotations_by_element(objects)
        #: What the document each element was kept from states of it.
        self._homes: dict[int, Stated] = {}
        #: The comment an element had before its first fold.
        self._comments: dict[int, str | None] = {}
        #: By element, property and key: the fragment that gave the value of
        #: one its home does not state.
        self.givers: dict[tuple[int, str, str | None], Stated] = {}
        #: What a fragment's element states, by its object id, as folded.
        self._folded: dict[int, Stated] = {}
        self._differences: dict[tuple[int, str, str | None], _Difference] = {}
        #: The fragment each Annotation it brought came from.
        self._origins: dict[int, str] = {}
        self._masks: dict[str, dict[str, str]] = {}
        self.ids = RenamedIds()
        #: The entries of each keyed property, as :meth:`finish` reads them.
        self._entries: dict[tuple[int, str], dict[str, Any]] = {}
        self._open: tuple[str, dict[int, list[spdx3.Annotation]]] = ("", {})

    def open_fragment(
        self,
        fragment: str,
        fragment_set: spdx3.SHACLObjectSet,
        kept: Iterable[spdx3.SHACLObject],
        id_map: Mapping[str, str],
    ) -> None:
        """Take *fragment*'s Annotations as those of the folds that follow,
        and *kept*, the elements it adds, as its own; *id_map*: the id of each
        that folds -> that of the one it folds into. Call it while each
        subject is still the fragment's own."""
        self.ids.folded[fragment] = dict(id_map)
        about = _annotations_by_element(
            fragment_set.objects, by_id=fragment_set.obj_by_id
        )
        self._open = (fragment, about)
        for obj in kept:
            if isinstance(obj, spdx3.Annotation):
                self._origins[id(obj)] = fragment
            elif isinstance(obj, spdx3.Element):
                self._homes[id(obj)] = Stated(
                    fragment, None, tuple(about.get(id(obj), ()))
                )

    def fold(self, survivor: spdx3.Element, obj: spdx3.Element) -> PropertyFold:
        """The fold of the open fragment's *obj* into *survivor*, before any
        property is merged."""
        self._comments.setdefault(id(survivor), survivor.comment)
        fragment, about = self._open
        stated = Stated(fragment, obj.comment, tuple(about.get(id(obj), ())))
        self._folded[id(obj)] = stated
        return PropertyFold(self, survivor, stated)

    def again(self, survivor: spdx3.Element, obj: spdx3.SHACLObject) -> PropertyFold:
        """The fold of *obj* into *survivor* that :meth:`fold` noted, for a
        property settled after the last fragment."""
        return PropertyFold(self, survivor, self._folded[id(obj)])

    def _giver(self, element: spdx3.Element, pyname: str, key: str | None) -> Stated:
        """The document that gave *element* the value it holds."""
        given = self.givers.get((id(element), pyname, key))
        if given is not None:
            return given
        home = self._homes.get(id(element))
        if home is None:
            home = Stated(None, None, tuple(self._base.get(id(element), ())))
        if home.comment is None:  # said once, for its claims to be read once
            comment = self._comments.get(id(element), element.comment)
            home = replace(home, comment=comment or "")
            self._homes[id(element)] = home
        return home

    def differs(
        self, fold: PropertyFold, of: tuple[str, str | None], kept: Any, dropped: Any
    ) -> None:
        """Note the two candidates of a difference (:class:`PropertyFold`)."""
        element, (pyname, key) = fold.element, of
        found = self._differences.setdefault(
            (id(element), pyname, key), _Difference(element, pyname, key)
        )
        giver = self._giver(element, pyname, key)
        for stated, value in ((giver, kept), (fold.stated, dropped)):
            text, name = value_of(value), field_of(pyname, key)
            candidate = candidate_of(stated, name, text)
            if candidate is not None and is_claimed(element, text):
                found.candidates.append(candidate)

    def finish(
        self,
        exporter: Spdx3JsonExporter,
        document: spdx3.SpdxDocument,
        roots: list[str],
    ) -> list[str]:
        """Write the records into *exporter*'s *document*, in the order of
        their elements and fields. Call it once nothing more folds or goes:
        what an element that went states differs no more. Return *roots*, the
        id of a record that another replaced as that one's."""
        if not isinstance(document.creationInfo, spdx3.CreationInfo):
            return roots
        objects = exporter.object_set.objects
        elements = {str(o.spdxId): o for o in objects if isinstance(o, spdx3.Element)}
        held = self._held(exporter)
        differences = self._by_field()
        replaced: dict[str, str] = {}
        numbers = count(1)
        gone: set[spdx3.Annotation] = set()
        for key in sorted(k for k in {*differences, *held} if k[0] in elements):
            element, records = elements[key[0]], held.get(key, [])
            stays = self._settle(element, key[1], differences.get(key, []), records)
            if stays is None:
                continue
            if isinstance(stays, cm.ConflictRecord):
                stays = write_record(exporter, document, key[0], stays, numbers)
            for old in records:
                if old.annotation is not stays:
                    gone.add(old.annotation)
                    replaced[require_spdx_id(old.annotation)] = require_spdx_id(stays)
        self.ids.replaced = replaced
        remove_annotations(exporter, gone)
        rewrite_references(exporter.object_set.objects, replaced, mapped_only=True)
        return [replaced.get(root, root) for root in roots]

    def _by_field(self) -> dict[tuple[str, str], list[_Difference]]:
        """The differences of each element and field, by the element's id:
        a relationship that folded into another gives it its own."""
        found: dict[tuple[str, str], list[_Difference]] = {}
        for one in self._differences.values():
            spdx_id = require_spdx_id(one.element)
            spdx_id = self.ids.relationships.get(spdx_id, spdx_id)
            key = (spdx_id, field_of(one.pyname, one.key))
            found.setdefault(key, []).append(one)
        return found

    def _held(self, exporter: Spdx3JsonExporter) -> dict[tuple[str, str], list[_Held]]:
        """The merge-made records the document holds, by element and
        field, those of one in an order no merge changes."""
        found: dict[tuple[str, str], list[_Held]] = {}
        for obj in exporter.object_set.objects:
            record = merge_made(obj) if isinstance(obj, spdx3.Annotation) else None
            if record is not None and isinstance(obj, spdx3.Annotation):
                key = (str(_endpoint_id(obj.subject)), record.field)
                found.setdefault(key, []).append(_Held(obj, record))
        for records in found.values():
            records.sort(key=_copy_order)
        return found

    def _settle(
        self,
        element: spdx3.Element,
        name: str,
        differences: list[_Difference],
        records: list[_Held],
    ) -> spdx3.Annotation | cm.ConflictRecord | None:
        """What says the conflict of the field *name* of *element*: the
        Annotation of *records* that says it already, a record to write, or
        nothing (one record of an element no fragment folded into, or values
        that are no two claims)."""
        named = [self._named(held) for held in records]
        of = property_of(element, name)
        now = [
            self._ids_now(of, one, self._origins.get(id(held.annotation)))
            for held, one in zip(records, named, strict=True)
        ]
        untouched = not differences and id(element) not in self._comments
        if untouched and len(records) == 1 and now == named:
            return None
        candidates = Candidates(name, self._masks.setdefault(name, {}))
        selected = [candidates.add_record(one) for one in now]
        met = [found for one in differences for found in one.candidates]
        for new in self._ids_now(of, met):
            candidates.add(new)
        standing = self._standing(element, name, candidates, [*selected, None][0])
        own = list(zip(records, named, selected, strict=True))
        kept = _as_said(own, candidates, standing)
        if kept is not None:
            return kept
        record = kept_record(candidates.record(standing, ties=self._ties))
        return _valid(record, element)

    def _named(self, held: _Held) -> list[cm.Candidate]:
        """The candidates of *held*, each naming its fragment."""
        fragment = self._origins.get(id(held.annotation))
        return [named_fragment(one, fragment) for one in held.record.candidates]

    def _ids_now(
        self,
        of: tuple[str, str | None] | None,
        candidates: list[cm.Candidate],
        fragment: str | None = None,
    ) -> list[cm.Candidate]:
        """*candidates*, *fragment*'s when given, with the id an element now
        has as the value that names it; as they are when the property *of*
        them holds text, which may equal an id and names nothing."""
        if of is None or of[0].rstrip("_") not in REFERENCE_FIELDS:
            return candidates
        found = []
        for one in candidates:
            value = self.ids.now(one.claim.value or "", fragment)
            found.append(replace(one, claim=replace(one.claim, value=value)))
        return found

    def _standing(
        self,
        element: spdx3.Element,
        name: str,
        candidates: Candidates,
        recorded: int | None,
    ) -> int | None:
        """Where the candidate of the value *element* has of the field *name*
        is in *candidates*; one is added for a value that no difference told
        of (a generated value that a fragment's replaced). *recorded*: where
        the one a record held selects is."""
        of = property_of(element, name)
        text = None if of is None else self._text(element, *of)
        if of is None or text is None:  # no value to compare: as recorded
            return recorded
        own = None
        if is_claimed(element, text):
            own = candidate_of(self._giver(element, *of), name, text)
        return candidates.standing(text, recorded, own)

    def _text(self, element: spdx3.Element, pyname: str, key: str | None) -> str | None:
        """The value *element* has of the property *pyname*, or of its entry
        *key*, as text; ``None`` for none."""
        if key is None:
            value = getattr(element, pyname, None)
        else:
            of = (id(element), pyname)
            if of not in self._entries:
                self._entries[of] = entries_of(element, pyname)
            value = self._entries[of].get(key)
        return None if _is_empty(value) else value_of(value)


def _annotations_by_element(
    objects: Iterable[spdx3.SHACLObject],
    *,
    by_id: Mapping[str, spdx3.SHACLObject] | None = None,
) -> dict[int, list[spdx3.Annotation]]:
    """The Annotations of *objects* by the object id of their subject, which
    no rename changes."""
    held = list(objects)
    if by_id is None:
        by_id = {str(o.spdxId): o for o in held if isinstance(o, spdx3.Element)}
    found: dict[int, list[spdx3.Annotation]] = {}
    for note in (o for o in held if isinstance(o, spdx3.Annotation)):
        subject = note.subject
        if isinstance(subject, spdx3.SHACLObject):
            found.setdefault(id(subject), []).append(note)
        else:
            found.setdefault(id(by_id.get(str(subject))), []).append(note)
    return found


def _valid(
    record: cm.ConflictRecord, element: spdx3.Element
) -> cm.ConflictRecord | None:
    """*record*, of *element*, in its written order; ``None`` when it breaks a
    rule of a conflict record."""
    problems = cm.conflict_problems(record)
    if problems:
        log.debug(
            "Merge: no conflict record of %s on %s: it breaks %s",
            loggable(record.field),
            loggable(require_spdx_id(element)),
            ", ".join(sorted({found.code for found in problems})),
        )
        return None
    return ordered_conflict(record)


def _as_said(
    held: list[tuple[_Held, list[cm.Candidate], int | None]],
    candidates: Candidates,
    standing: int | None,
) -> spdx3.Annotation | None:
    """The Annotation of the records *held* (each with its candidates and
    where its selected one is in *candidates*) that says *candidates* with
    *standing* already, ``None`` for none. Of several copies, one with a bad
    entry is not the one kept, and what goes with such a copy is said."""
    for one, own, at in held:
        usable = len(held) == 1 or not cm.conflict_problems(one.record)
        if usable and at == standing and candidates.are(own):
            for other, _, _ in held:
                if other is not one:
                    kept_record(other.record)
            return one.annotation
    return None


def _copy_order(held: _Held) -> tuple[bool, str, str]:
    """Where *held* sorts among the records of one field: a sound one before
    one with a bad entry of ``agrees``, so that of two copies the sound one
    is kept."""
    bad = bool(cm.conflict_problems(held.record))
    return bad, str(held.annotation.statement), str(held.annotation.spdxId)


def write_record(
    exporter: Spdx3JsonExporter,
    document: spdx3.SpdxDocument,
    subject: str,
    record: cm.ConflictRecord,
    numbers: Iterator[int],
) -> spdx3.Annotation:
    """*record* as a new Annotation of the element *subject*, stated by the
    merge's *document*, its id the next of *numbers*."""
    spdx_id = mint_extra_id(
        require_spdx_id(document),
        annotation_id_prefix(cm.CONFLICT_KIND),
        exporter.object_set.obj_by_id,
        numbers=numbers,
    )
    annotation = build_conflict_record_annotation(
        subject,
        record,
        cast(spdx3.CreationInfo, document.creationInfo),
        spdx_id,
    )
    exporter.add_annotation(annotation)
    return annotation
