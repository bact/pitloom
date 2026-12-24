# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``conflict/2`` records a merge makes: one for each field of an element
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

import json
import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom._log_text import loggable
from pitloom.assemble.spdx3._fragments_equal import same_json
from pitloom.assemble.spdx3._fragments_ids import mint_extra_id
from pitloom.assemble.spdx3._fragments_model_names import remove_annotations
from pitloom.assemble.spdx3._fragments_refs import _endpoint_id, _find_main_document
from pitloom.assemble.spdx3._fragments_rewrite import rewrite_references
from pitloom.assemble.spdx3._fragments_stated import (
    Stated,
    candidate_claim,
    field_of,
    is_claimed,
    named_fragment,
    value_of,
)
from pitloom.assemble.spdx3.provenance import (
    CONFLICT_ID_PREFIX,
    build_conflict_record_annotation,
)
from pitloom.core import claim as cm
from pitloom.core.claim.conflict import ordered_conflict, parse_conflict_statement
from pitloom.core.internal_error import reraise_internal
from pitloom.export._spdx3_credentials import masked_record_value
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

    def value(self) -> Any:
        """The value the element now holds."""
        held = getattr(self.element, self.pyname, None)
        if self.key is None:
            return held
        return next((one.value for one in held or () if one.key == self.key), None)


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
        self._open: tuple[str, dict[int, list[spdx3.Annotation]]] = ("", {})

    def open_fragment(
        self,
        fragment: str,
        fragment_set: spdx3.SHACLObjectSet,
        kept: Iterable[spdx3.SHACLObject],
    ) -> None:
        """Take *fragment*'s Annotations as those of the folds that follow,
        and *kept*, the elements it adds, as its own. Call it while each
        subject is still the fragment's own."""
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
        return home._replace(comment=self._comments[id(element)])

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
            text, name = value_of(value), field_of(element, pyname, key)
            claim = candidate_claim(stated, name, text) if is_claimed(text) else None
            if claim is not None:
                _add(
                    found.candidates,
                    cm.Candidate(
                        claim=claim, status=cm.PASSED_OVER, fragment=stated.fragment
                    ),
                )

    def finish(self, exporter: Spdx3JsonExporter) -> dict[str, str]:
        """Write the records into *exporter*'s document, in the order of
        their elements and fields; none in an object set with no document.
        The id of each record that another replaced -> that one's."""
        document = _find_main_document(exporter.object_set)
        info = None if document is None else document.creationInfo
        if document is None or not isinstance(info, spdx3.CreationInfo):
            return {}
        namespace, ids = require_spdx_id(document), exporter.object_set.obj_by_id

        def written(subject: str, record: cm.ConflictRecord) -> spdx3.Annotation:
            annotation = build_conflict_record_annotation(
                subject,
                record,
                info,
                mint_extra_id(namespace, CONFLICT_ID_PREFIX, ids),
            )
            exporter.add_annotation(annotation)
            return annotation

        held = self._held(exporter)
        differences = {
            (
                require_spdx_id(one.element),
                field_of(one.element, one.pyname, one.key),
            ): one
            for one in self._differences.values()
        }
        due = [key for key, records in held.items() if len(records) > 1]
        replaced: dict[str, str] = {}
        gone: set[spdx3.Annotation] = set()
        for key in sorted({*differences, *due}):
            records = held.get(key, [])
            stays = self._settle(key, differences.get(key), records)
            if stays is None:
                continue
            if isinstance(stays, cm.ConflictRecord):
                stays = written(key[0], stays)
            for old in records:
                if old.annotation is not stays:
                    gone.add(old.annotation)
                    replaced[require_spdx_id(old.annotation)] = require_spdx_id(stays)
        remove_annotations(exporter, gone)
        rewrite_references(exporter.object_set.objects, replaced, mapped_only=True)
        return replaced

    def _held(self, exporter: Spdx3JsonExporter) -> dict[tuple[str, str], list[_Held]]:
        """The merge-made records the document holds, by element and
        field, those of one in an order no merge changes."""
        found: dict[tuple[str, str], list[_Held]] = {}
        for obj in exporter.object_set.objects:
            record = _merge_made(obj) if isinstance(obj, spdx3.Annotation) else None
            if record is not None and isinstance(obj, spdx3.Annotation):
                key = (str(_endpoint_id(obj.subject)), record.field)
                found.setdefault(key, []).append(_Held(obj, record))
        for records in found.values():
            records.sort(
                key=lambda one: (one.annotation.statement, str(one.annotation.spdxId))
            )
        return found

    def _settle(
        self,
        key: tuple[str, str],
        difference: _Difference | None,
        records: list[_Held],
    ) -> spdx3.Annotation | cm.ConflictRecord | None:
        """What says the conflict of *key*, an element's id and a field: the
        Annotation of *records* that says it already, a record to write, or
        nothing (the values are no two claims)."""
        candidates: list[cm.Candidate] = []
        for one in records:
            origin = self._origins.get(id(one.annotation))
            for candidate in one.record.candidates:
                _add(candidates, named_fragment(candidate, origin))
        for candidate in difference.candidates if difference else ():
            _add(candidates, candidate)
        value = (
            _selected(records[0].record)
            if difference is None
            else value_of(difference.value())
        )
        found = (n for n, c in enumerate(candidates) if _same(c.claim.value, value))
        at = next(found, None)
        standing = None if at is None else candidates[at].claim.value
        if at is not None and value != standing == _shown(value):
            # The element has the credential that an earlier merge masked:
            # the record states it, so that the exporter masks both.
            claim = replace(candidates[at].claim, value=value)
            candidates[at] = replace(candidates[at], claim=claim)
            standing, records = value, []
        for one in records:
            held = _selected(one.record)
            if len(one.record.candidates) == len(candidates) and (
                held == standing or _same(held, standing)
            ):
                return one.annotation
        record = self._record(key[1], candidates, standing)
        problems = cm.conflict_problems(record)
        if problems:
            log.debug(
                "Merge: no conflict record of %s on %s: it breaks %s",
                loggable(key[1]),
                loggable(key[0]),
                ", ".join(sorted({found.code for found in problems})),
            )
            return None
        return ordered_conflict(record)

    def _record(
        self, name: str, candidates: list[cm.Candidate], standing: str | None
    ) -> cm.ConflictRecord:
        """The record of *candidates* of the field *name*, the one of the
        value *standing* ``selected``: by ``source-order``, or by
        ``tie-break`` over the other files of a directory. With none (what
        stands is a placeholder) no rule is named."""
        rules: tuple[tuple[str, str], ...] = ()
        marked: list[cm.Candidate] = []
        for one in candidates:
            stands = not rules and _same(one.claim.value, standing)
            if stands:
                tie = self._ties and one.fragment is not None
                rules = ((name, cm.RULE_TIE_BREAK if tie else cm.RULE_SOURCE_ORDER),)
            marked.append(
                replace(
                    one,
                    status=cm.SELECTED if stands else cm.PASSED_OVER,
                    slot=name if stands else None,
                )
            )
        return cm.ConflictRecord(field=name, candidates=tuple(marked), rules=rules)


def _annotations_by_element(
    objects: Iterable[spdx3.SHACLObject],
    *,
    by_id: Mapping[str, spdx3.SHACLObject] | None = None,
) -> dict[int, list[spdx3.Annotation]]:
    """The Annotations of *objects* by the object id of their subject, which
    no rename changes; in id order."""
    held = list(objects)
    if by_id is None:
        by_id = {str(o.spdxId): o for o in held if isinstance(o, spdx3.Element)}
    notes = [o for o in held if isinstance(o, spdx3.Annotation)]
    found: dict[int, list[spdx3.Annotation]] = {}
    for note in sorted(notes, key=lambda one: str(one.spdxId)):
        subject = note.subject
        if isinstance(subject, spdx3.SHACLObject):
            found.setdefault(id(subject), []).append(note)
        else:
            found.setdefault(id(by_id.get(str(subject))), []).append(note)
    return found


def _shown(value: str | None) -> str | None:
    """*value* as a record is written: its credentials masked."""
    return None if value is None else masked_record_value(value)


def _same(first: str | None, second: str | None) -> bool:
    """Whether two values are one: equal, one JSON in two spellings, which
    the merge folds without a word, or one of them the other with its
    credentials masked, as an earlier merge wrote it. Two that differ in a
    credential alone are two."""
    if first is None or second is None:
        return False
    return (
        first == second
        or same_json(first, second)
        or first == _shown(second)
        or _shown(first) == second
    )


def _add(candidates: list[cm.Candidate], new: cm.Candidate) -> None:
    """Add *new* to *candidates* unless one has its value: the first that
    stated a value stands for it."""
    if not any(_same(one.claim.value, new.claim.value) for one in candidates):
        candidates.append(new)


def _selected(record: cm.ConflictRecord) -> str | None:
    """The value ``selected`` in *record*."""
    for one in record.candidates:
        if one.status == cm.SELECTED:
            return one.claim.value
    return None


def _merge_made(annotation: spdx3.Annotation) -> cm.ConflictRecord | None:
    """The conflict record of *annotation* when a merge made it (a candidate
    names its fragment) and it breaks no rule; else ``None``: it is left as
    it is."""
    text = annotation.statement or ""
    if cm.CONFLICT_SCHEMA not in text:
        return None
    try:
        statement = json.loads(text)
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    record = parse_conflict_statement(statement).usable_record
    if record is None or all(one.fragment is None for one in record.candidates):
        return None
    return record
