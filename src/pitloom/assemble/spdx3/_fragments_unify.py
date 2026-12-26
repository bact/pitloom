# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Unification of the elements of SPDX 3 fragment files.

See also: :mod:`pitloom.assemble.spdx3.fragments` (facade and merge
orchestration), :mod:`pitloom.assemble.spdx3._fragments_props` (property
merging), :mod:`pitloom.assemble.spdx3._fragments_hashes` (digest conflicts),
:mod:`pitloom.assemble.spdx3._fragments_hash_index` (the lookup by digest),
:mod:`pitloom.assemble.spdx3._fragments_licenses` (licence unification),
:mod:`pitloom.assemble.spdx3._fragments_ids` (ids minted during a merge),
:mod:`pitloom.assemble.spdx3._fragments_model_names` (a base model's name),
:mod:`pitloom.assemble.spdx3._fragments_generated` (the values Pitloom
generated for it) and :mod:`pitloom.assemble.spdx3._fragments_evidence` (a
``not_measured`` entry a merged value supersedes).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Sequence
from typing import Any, cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_annotations import AnnotationsAbout, lookup_rank
from pitloom.assemble.spdx3._fragments_concluded import PitloomConclusions
from pitloom.assemble.spdx3._fragments_conflicts import MergeConflicts
from pitloom.assemble.spdx3._fragments_events import (
    UnificationEvents,
    record_unification,
)
from pitloom.assemble.spdx3._fragments_evidence import drop_superseded_absences
from pitloom.assemble.spdx3._fragments_generated import GeneratedValues
from pitloom.assemble.spdx3._fragments_hash_index import HASHABLE_TYPES, HashIndex
from pitloom.assemble.spdx3._fragments_id_owners import IdOwners
from pitloom.assemble.spdx3._fragments_ids import rename_id_clash
from pitloom.assemble.spdx3._fragments_licenses import (
    LICENSE_TYPES,
    LicenseObject,
    find_license_survivor,
    is_another_licence,
    register_license,
)
from pitloom.assemble.spdx3._fragments_model_names import ModelNames
from pitloom.assemble.spdx3._fragments_one_edge import HeldEdges, differs_in
from pitloom.assemble.spdx3._fragments_package_groups import PackageGroups
from pitloom.assemble.spdx3._fragments_props import _merge_properties, _signature
from pitloom.assemble.spdx3._fragments_rewrite import (
    ENVELOPE_TYPES,
    envelope_roots,
    move_id,
    rewrite_references,
)
from pitloom.assemble.spdx3._fragments_sources import RelationshipSources
from pitloom.assemble.spdx3._run_record_merge import RunReach
from pitloom.assemble.spdx3._run_record_values import held_values
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

log = logging.getLogger(__name__)

_HASHABLE_TYPES = HASHABLE_TYPES
_STRUCTURAL_TYPES: tuple[type, ...] = (spdx3.Agent, spdx3.Tool)


def _canonical_merge_key(obj: spdx3.SHACLObject) -> tuple[Any, ...]:
    """Deterministic sort key of the objects of a set, for unification.

    Canonical: this order drives :class:`_MergeIndex` construction and
    :func:`_merge_fragment_set`'s iteration, which decides which duplicate
    survives when :meth:`_MergeIndex.find_structural_duplicate` returns the
    first match -- whose properties SBOM output has, not just their order.
    Changing this key changes SBOM output content; re-verify
    ``test_graph_element_ordering`` and
    ``test_combined_output_is_deterministic`` after any change here."""
    obj_id: str = getattr(obj, "_id", None) or ""
    return (type(obj).__name__, obj_id, _signature(obj))


def _as_element(obj: spdx3.SHACLObject) -> spdx3.Element:
    """Narrow *obj* to :class:`~spdx_python_model.bindings.v3_0_1.Element`."""
    return cast(spdx3.Element, obj)


# pylint: disable-next=too-many-instance-attributes
class _MergeIndex:
    """Cumulative unification state across fragments.

    *namespace* (the main document's id) is where a fragment element that
    must be kept apart from a holder of its id gets its new id; without
    one, the id's own namespace. *ties*: as for
    :class:`~pitloom.assemble.spdx3._fragments_conflicts.MergeConflicts`.
    *fragments*: the path and the elements of each. All are read before the
    first merges: which packages are one, and which id is registry-pinned,
    must not depend on the order."""

    def __init__(
        self,
        exporter: Spdx3JsonExporter,
        namespace: str | None = None,
        *,
        ties: bool = False,
        fragments: Sequence[tuple[str, Iterable[spdx3.SHACLObject]]] = (),
    ) -> None:
        self.exporter = exporter
        self.namespace = namespace
        #: The document's Annotations as a fragment finds them.
        self.annotations = AnnotationsAbout((), (), (), {}, self.held_id)
        self.own_objects = tuple(exporter.object_set.objects)
        #: The elements each id was given to, and the ids referred to.
        self.owners = IdOwners(self.own_objects, self.find_by_id)
        self.adopts_roots = ties
        self.hashes = HashIndex(
            PackageGroups([self.own_objects, *(objects for _, objects in fragments)])
        )
        self.sources_of = RelationshipSources(self.own_objects, self.held_id)
        self.sources: dict[str, set[str]] = {}
        for source, objects in (("", self.own_objects), *fragments):
            self.note_source(source, objects)
        self.structural: dict[type, list[spdx3.SHACLObject]] = {}
        #: The base's models; :meth:`ModelNames.finish` settles their names.
        self.model_names = ModelNames(exporter, exporter.object_set.objects)
        #: The properties of those models that Pitloom generated.
        self.generated = GeneratedValues(self.model_names, exporter.object_set.objects)
        #: The licences Pitloom concluded in the base and each fragment.
        self.conclusions = PitloomConclusions(exporter)
        self.edges = HeldEdges(self.held_id, self.conclusions.is_ours)
        #: The fields two documents of the merge state differently.
        self.conflicts = MergeConflicts(self.own_objects, ties=ties)
        #: Each element folded into, by object id (:meth:`finish`).
        self.folded: dict[int, spdx3.SHACLObject] = {}
        #: The ids of the document's own relationships, kept first
        #: (:mod:`pitloom.assemble.spdx3._fragments_relationships`).
        self.own_relationships = frozenset(
            require_spdx_id(o)
            for o in exporter.object_set.objects
            if isinstance(o, spdx3.Relationship)
        )
        #: The elements each run record reaches, through every fold and
        #: rename (:class:`~pitloom.assemble.spdx3._run_record_merge.RunReach`).
        self.run_reach = RunReach(exporter.object_set.objects, namespace)
        #: What each reference of the current fragment to an id no element
        #: keeps becomes (:meth:`open_ids`), the current fragment's own ids,
        #: the same map for the whole merge, and the ids the fragments
        #: merged so far root: all but the second follow an element that
        #: :meth:`promote` gives another id.
        self.id_map: dict[str, str] = {}
        self.fragment_ids: set[str] = set()
        self.dropped: dict[str, str] = {}
        self.roots: list[str] = []
        for obj in sorted(exporter.object_set.objects, key=_canonical_merge_key):
            self._index(obj)

    def _index(self, obj: spdx3.SHACLObject) -> None:
        self.hashes.add(obj)
        if isinstance(obj, _STRUCTURAL_TYPES):
            self.structural.setdefault(type(obj), []).append(obj)

    def fold(self, survivor: spdx3.SHACLObject, obj: spdx3.SHACLObject) -> None:
        """Fold the fields of *obj* into *survivor*, found by a SHA-256 it
        gains too; a base model's fold is noted before its generated values
        are replaced, which reads the note."""
        self.folded.setdefault(id(survivor), survivor)
        self.conclusions.fold(survivor, obj)
        skip = self.model_names.record(survivor, obj)
        fold = self.conflicts.fold(_as_element(survivor), _as_element(obj))
        for pyname in self.generated.replace(survivor, obj):
            fold.filled(pyname)
        before, incoming = held_values(survivor), held_values(obj)
        _merge_properties(_as_element(survivor), _as_element(obj), skip, fold)
        self.hashes.add(survivor)
        self.run_reach.fold(_as_element(survivor), _as_element(obj), before, incoming)

    def _dropped_for_good(self) -> dict[str, str]:
        """:attr:`dropped`, less the ids an element holds again."""
        held = self.exporter.object_set.obj_by_id
        return {old: new for old, new in self.dropped.items() if old not in held}

    def held_id(self, spdx_id: str) -> str:
        """The id of the element the document names as *spdx_id*: a
        reference to an id dropped since is settled only in :meth:`finish`."""
        if spdx_id in self.exporter.object_set.obj_by_id:
            return spdx_id
        return self.dropped.get(spdx_id, spdx_id)

    def open_ids(self, objects: Iterable[spdx3.SHACLObject]) -> None:
        """Start the id map of a fragment of *objects*. It may name an element of
        another by an id dropped before (it enriches one of two SBOMs of a
        model); an id of its own is its own."""
        self.fragment_ids = {
            str(o.spdxId) for o in objects if isinstance(o, spdx3.Element) and o.spdxId
        }
        self.id_map = {
            old: new
            for old, new in self._dropped_for_good().items()
            if old not in self.fragment_ids
        }
        self.sources_of.open_fragment(objects, self.id_map)
        self.conclusions.records.open_fragment(self.id_map)

    def note_dropped(self, dropped_id: str, survivor_id: str) -> None:
        """Map *dropped_id*, of the current fragment, to the element it is
        folded into. Of two elements an id had, other fragments name the
        first, or one kept under the id, from then on."""
        self.id_map[dropped_id] = survivor_id
        self.dropped.setdefault(dropped_id, survivor_id)

    def settle(self, objects: Iterable[spdx3.SHACLObject]) -> dict[str, str]:
        """Point what *objects* of the document name by an id dropped later
        at the element kept; return those ids, each with the kept one's."""
        gone = self._dropped_for_good()
        self.owners.settle(objects, gone)
        return gone

    def _settle_all(self) -> None:
        """:meth:`settle` the document, and its fragments' roots."""
        self.conflicts.ids.gone = gone = self.settle(self.exporter.object_set.objects)
        self.owners.settle_roots(gone)
        self.conclusions.records.follow(gone)
        self.roots = [gone.get(root, root) for root in self.roots]

    def finish(self) -> None:
        """Settle what needs every fragment folded: the references to an id
        a later fragment dropped, the base models' names
        (:meth:`ModelNames.finish`), then the ``not_measured`` provenance a
        merged value supersedes (:func:`drop_superseded_absences`) on the
        elements a fragment folded into, and a licence Pitloom concluded
        that a fragment concludes otherwise
        (:class:`PitloomConclusions`). The conflict records come later
        (:meth:`MergeConflicts.finish`)."""
        self._settle_all()
        self.model_names.finish(self.conflicts)
        drop_superseded_absences(self.exporter, self.folded.values())
        self.conclusions.drop_superseded(self.roots if self.adopts_roots else ())

    def note_source(self, source: str, objects: Iterable[spdx3.SHACLObject]) -> None:
        """Record that *source* (the base document, ``""``, or a fragment
        path) holds an id in each of *objects*' namespaces."""
        for obj in objects:
            spdx_id = getattr(obj, "spdxId", None)
            if spdx_id:
                namespace = str(spdx_id).partition("#")[0]
                self.sources.setdefault(namespace, set()).add(source)

    def outranks(self, candidate: spdx3.SHACLObject, holder: spdx3.SHACLObject) -> bool:
        """True when *candidate*'s id is more likely registry-pinned than
        *holder*'s: its id is free in the document and its namespace is held
        by more sources. A minted id's namespace belongs to its one fragment;
        a pinned id's is shared by all that use the registry. A tie keeps
        *holder*, the earlier."""

        def held_by(obj: spdx3.SHACLObject) -> int:
            spdx_id = str(getattr(obj, "spdxId", "")).partition("#")[0]
            return len(self.sources.get(spdx_id, ()))

        candidate_id = str(getattr(candidate, "spdxId", ""))
        return self.find_by_id(candidate_id) is None and held_by(candidate) > held_by(
            holder
        )

    def promote(
        self, survivor: spdx3.Element, new_id: str, events: UnificationEvents
    ) -> str:
        """Give the kept *survivor* the id *new_id* (held by no element) and
        point every reference, recorded event, root, folded element and
        registry record at it; return the old id. The old id's recorded
        registry key moves to *new_id* unless *new_id* has one of its own.
        An element of the current fragment that has the old id is another
        one: the fragment's references to that id stay."""
        old_id = require_spdx_id(survivor)
        self.owners.promoted(old_id, survivor)
        move_id(self.exporter.object_set, survivor, new_id)
        rewrite_references(self.exporter.object_set.objects, {old_id: new_id})
        for ids in (self.id_map, self.dropped):
            ids.update({gone: new_id for gone, kept in ids.items() if kept == old_id})
        self.dropped[old_id] = new_id
        if old_id not in self.fragment_ids:
            self.id_map[old_id] = new_id
        self.roots = [new_id if root == old_id else root for root in self.roots]
        self.conflicts.ids.promoted(old_id, new_id)
        if old_id in events:
            events[new_id] = events.pop(old_id)
        non_readers = self.exporter.registry_non_readers
        if old_id in non_readers:
            non_readers.discard(old_id)
            non_readers.add(new_id)
        keys = self.exporter.registry_keys
        if old_id in keys:
            keys.setdefault(new_id, keys.pop(old_id))
        hashes = self.exporter.registry_hashes
        if old_id in hashes:
            hashes.setdefault(new_id, hashes.pop(old_id))
        return old_id

    def find_by_id(self, spdx_id: str) -> spdx3.SHACLObject | None:
        """The element holding *spdx_id*, whatever its type."""
        return self.exporter.object_set.find_by_id(spdx_id)

    def find_same_id(self, obj: spdx3.SHACLObject) -> spdx3.SHACLObject | None:
        """The element of the document that the fragment's *obj* is by its id:
        the one of its id and type, unless a digest or the licence tells them
        apart; for a relationship of an id that another one holds, itself met
        before under another id."""
        held = self.find_by_id(str(getattr(obj, "spdxId", None) or ""))
        if held is None:
            return None
        if differs_in(held, obj, self.id_map, self.held_id):
            return self.edges.find(obj)
        if isinstance(obj, spdx3.Relationship) and self.sources_of.differ(held, obj):
            return self.edges.take(self.sources_of.find_renamed(obj))
        if type(held) is not type(obj) or not self.hashes.is_one(held, obj):
            return None
        another = is_another_licence(held, obj, self.id_map, self.held_id)
        return None if another else held

    def keep_apart(self, obj: spdx3.Element) -> None:
        """Rename *obj*, about to be kept, when another element (see
        :func:`_find_survivor`) holds its id: never two elements with one id.
        The new id is none of the document's, the fragment's or those dropped,
        and joins the fragment's."""
        spdx_id = getattr(obj, "spdxId", None)
        holder = self.find_by_id(spdx_id) if spdx_id else None
        if holder is None:
            return
        namespace = str(spdx_id).partition("#")[0]
        if not isinstance(obj, spdx3.Annotation):  # one keeps its own
            namespace = self.namespace or namespace
        taken = (self.exporter.object_set.obj_by_id, self.fragment_ids, self.dropped)
        of_two = self.sources_of.differ(holder, obj)
        another = of_two or differs_in(holder, obj, self.id_map, self.held_id)
        new_id = rename_id_clash(
            obj,
            holder,
            namespace,
            *taken,
            clash=not another,
            stated=self.hashes.algorithm(holder, obj),
        )
        if another:
            self.edges.renamed(str(spdx_id), new_id, of_two=of_two)
        self.fragment_ids.add(new_id)
        self.sources_of.renamed(str(spdx_id), obj)
        self.conclusions.records.renamed(str(spdx_id), new_id)
        if isinstance(obj, LICENSE_TYPES):  # an expression names it by a string
            self.id_map[str(spdx_id)] = new_id

    def find_structural_duplicate(
        self, obj: spdx3.SHACLObject
    ) -> spdx3.SHACLObject | None:
        signature = _signature(obj)
        for existing in self.structural.get(type(obj), []):
            if _signature(existing) == signature:
                return existing
        return None

    def register(self, obj: spdx3.SHACLObject) -> None:
        """Keep *obj* in the document; one a record of its own run reaches
        carries values of that run."""
        if isinstance(obj, LICENSE_TYPES):
            register_license(obj, self.exporter)
        else:
            self.exporter.object_set.add(obj)
        self._index(obj)
        self.run_reach.kept(obj)


def _find_survivor(
    obj: spdx3.SHACLObject,
    index: _MergeIndex,
    pending_licenses: dict[tuple[str, str], LicenseObject],
) -> tuple[spdx3.SHACLObject | str | None, str]:
    """What *obj* unifies with, and by which criterion: by id (same type
    only, and no conflicting digest), licence key, SHA-256, then structure.
    A ``None`` survivor keeps *obj*. A licence survivor is an id (its
    fields are not folded); any other is the object to fold *obj* into.

    An id held with a conflicting digest or by another licence skips only the
    id criterion: the same bytes or licence elsewhere still unify, else
    :meth:`_MergeIndex.keep_apart` renames *obj* (and warns). An id of
    another relationship (:func:`differs_in`), or of one from another element
    than *obj* is (:class:`RelationshipSources`), leaves the one of another id,
    or none. :class:`AnnotationsAbout` has the rule of an Annotation."""
    if isinstance(obj, spdx3.Annotation):
        return index.annotations.find(obj), "id"
    by_id = index.find_same_id(obj)
    if by_id is not None:
        return by_id, "id"
    if isinstance(obj, LICENSE_TYPES):
        found = find_license_survivor(
            obj, index.exporter, pending_licenses, index.id_map
        )
        return found, "license" if found else ""
    if isinstance(obj, _HASHABLE_TYPES):
        element = _as_element(obj)
        by_hash = index.hashes.find(element)
        if by_hash is not None:
            return by_hash, "sha256"
        held = index.find_by_id(require_spdx_id(element))
        if type(held) is not type(obj):
            index.hashes.warn_if_other(element)
    structural_dup = None
    if isinstance(obj, _STRUCTURAL_TYPES):
        structural_dup = index.find_structural_duplicate(obj)
    return structural_dup, "structural" if structural_dup is not None else ""


def _resolve_ids(
    obj: spdx3.SHACLObject,
    survivor: spdx3.SHACLObject | str,
    criterion: str,
    index: _MergeIndex,
    events: UnificationEvents,
) -> tuple[str, str]:
    """Return ``(survivor_id, dropped_id)`` for *obj* folded into *survivor*;
    a ``sha256`` match swaps the two when *obj* outranks the survivor."""
    dropped_id = require_spdx_id(_as_element(obj))
    if isinstance(survivor, str):
        return survivor, dropped_id
    survivor_id = require_spdx_id(_as_element(survivor))
    if criterion == "sha256" and index.outranks(obj, survivor):
        return dropped_id, index.promote(_as_element(survivor), dropped_id, events)
    return survivor_id, dropped_id


def _merge_fragment_set(
    fragment_set: spdx3.SHACLObjectSet,
    index: _MergeIndex,
    fragment_file: str,
    events: UnificationEvents,
) -> None:
    """Unify and add every top-level element of *fragment_set* into
    *index*'s exporter; add the ids its envelopes root (see
    :func:`~pitloom.assemble.spdx3._fragments_rewrite.envelope_roots`) to its roots.
    Two passes: first a survivor for every element, then every element
    reference becomes the survivor's id string, on the elements folded into
    a survivor as on the kept ones, before any fields are folded -- a
    deserialised fragment links its references as objects, the document
    holds ids, and the two must compare equal. The first pass renames a kept
    element, so references to it follow; its old id stays the other's."""
    index.run_reach.open_fragment(fragment_set, fragment_file)
    index.conclusions.open_document(fragment_set.objects)
    folds: list[tuple[spdx3.SHACLObject, spdx3.SHACLObject]] = []
    kept: list[spdx3.SHACLObject] = []
    envelopes: list[spdx3.SHACLObject] = []
    pending_licenses: dict[tuple[str, str], LicenseObject] = {}

    objects = sorted(fragment_set.objects, key=_canonical_merge_key)
    objects.sort(key=lookup_rank)
    index.open_ids(objects)
    index.owners.open_fragment()
    id_map = index.id_map
    index.annotations = AnnotationsAbout(
        index.exporter.object_set.objects,
        objects,
        index.own_objects,
        id_map,
        index.held_id,
    )
    index.edges.open_fragment(index.exporter.object_set.objects, objects, id_map)
    for obj in objects:
        if isinstance(obj, ENVELOPE_TYPES):
            envelopes.append(obj)
            continue
        index.conclusions.records.point(obj)  # before it is compared
        survivor, criterion = _find_survivor(obj, index, pending_licenses)
        if survivor is None:
            index.owners.hold(obj)
            index.sources_of.note(obj, obj)
            index.keep_apart(_as_element(obj))
            kept.append(obj)
            continue
        own_id = require_spdx_id(_as_element(obj))
        survivor_id, dropped_id = _resolve_ids(obj, survivor, criterion, index, events)
        index.note_dropped(own_id, survivor_id)
        index.owners.fold(own_id, obj, survivor)
        if not isinstance(survivor, str):
            index.sources_of.note(survivor, obj)
        if criterion in ("id", "sha256") and not isinstance(survivor, str):
            folds.append((survivor, obj))
        if criterion in ("license", "sha256"):
            record_unification(
                events, survivor_id, criterion, dropped_id, fragment_file
            )

    # While each Annotation's subject is still the fragment's own.
    index.model_names.open_fragment(kept, index.fragment_ids, folds)
    index.conflicts.open_fragment(fragment_file, fragment_set, kept, id_map)
    index.owners.point(
        (obj for obj in objects if not isinstance(obj, ENVELOPE_TYPES)),
        envelope_roots(envelopes, {}) if index.adopts_roots else (),
        index.fragment_ids,
        id_map,
    )
    index.settle(survivor for survivor, _ in folds)  # as *obj* is now
    for survivor, obj in folds:
        index.fold(survivor, obj)
    for obj in kept:
        index.register(obj)
    index.roots += envelope_roots(envelopes, id_map)
