# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Unification of the elements of SPDX 3 fragment files.

See also: :mod:`pitloom.assemble.spdx3.fragments` (facade and merge
orchestration), :mod:`pitloom.assemble.spdx3._fragments_props` (property
merging), :mod:`pitloom.assemble.spdx3._fragments_hashes` (digest conflicts),
:mod:`pitloom.assemble.spdx3._fragments_licenses` (licence unification),
:mod:`pitloom.assemble.spdx3._fragments_ids` (ids minted during a merge),
:mod:`pitloom.assemble.spdx3._fragments_model_names` (a base model's name),
:mod:`pitloom.assemble.spdx3._fragments_generated` (the values Pitloom
generated for it) and :mod:`pitloom.assemble.spdx3._fragments_evidence` (a
``not_measured`` entry a merged value supersedes).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import Any, NamedTuple, cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_annotations import AnnotationsAbout, lookup_rank
from pitloom.assemble.spdx3._fragments_evidence import drop_superseded_absences
from pitloom.assemble.spdx3._fragments_generated import GeneratedValues
from pitloom.assemble.spdx3._fragments_hashes import (
    hash_conflict,
    warn_if_same_name_different_hash,
)
from pitloom.assemble.spdx3._fragments_ids import rename_id_clash
from pitloom.assemble.spdx3._fragments_licenses import (
    LICENSE_TYPES,
    find_license_survivor,
    register_license,
)
from pitloom.assemble.spdx3._fragments_model_names import ModelNames
from pitloom.assemble.spdx3._fragments_props import (
    _class_properties,
    _merge_properties,
    _signature,
)
from pitloom.assemble.spdx3._fragments_refs import same_lineage
from pitloom.assemble.spdx3._run_record_merge import RunReach, element_hashes
from pitloom.export.hashes import sha256_of
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id

log = logging.getLogger(__name__)

#: A recorded fragment-unification event: survivor id -> criterion ->
#: ``{"unified": set of dropped distinct ids, "fragments": set of origin paths}``.
_UnificationEvents = dict[str, dict[str, dict[str, set[str]]]]

#: The envelope types of a fragment: kept apart from its elements.
ENVELOPE_TYPES: tuple[type, ...] = (spdx3.SpdxDocument, spdx3.Bom)
_ENVELOPE_TYPES = ENVELOPE_TYPES

_HASHABLE_TYPES: tuple[type, ...] = (
    spdx3.software_File,
    spdx3.dataset_DatasetPackage,
    spdx3.software_Package,
)

_STRUCTURAL_TYPES: tuple[type, ...] = (spdx3.Agent, spdx3.Tool)


def _canonical_merge_key(obj: spdx3.SHACLObject) -> tuple[Any, ...]:
    """Deterministic sort key for iterating a ``SHACLObjectSet`` during
    fragment unification.

    Canonical: this order drives :class:`_MergeIndex` construction and
    :func:`_merge_fragment_set`'s iteration, which decides which
    duplicate element survives when
    :meth:`_MergeIndex.find_structural_duplicate` returns the first
    match -- i.e. it determines which object's properties become the
    merged, canonical ones in SBOM output, not just iteration order.
    Changing this key changes SBOM output content; re-verify
    ``test_graph_element_ordering`` and
    ``test_combined_output_is_deterministic`` after any change here.
    """
    obj_id: str = getattr(obj, "_id", None) or ""
    return (type(obj).__name__, obj_id, _signature(obj))


def _as_element(obj: spdx3.SHACLObject) -> spdx3.Element:
    """Narrow *obj* to :class:`~spdx_python_model.bindings.v3_0_1.Element`."""
    return cast(spdx3.Element, obj)


class _Rewrite(NamedTuple):
    """One :func:`rewrite_references`: its *id_map* and *mapped_only*, and
    the objects *seen*."""

    id_map: dict[str, str]
    mapped_only: bool
    seen: set[int]


def _as_id_ref(value: Any, how: _Rewrite) -> Any:
    """*value* with an element reference as the id string of the element
    that survives the merge; an object with no id is rewritten in place."""
    if isinstance(value, spdx3.Element) and value.spdxId:
        spdx_id = str(value.spdxId)
        return how.id_map.get(spdx_id, value if how.mapped_only else spdx_id)
    if isinstance(value, spdx3.SHACLObject):
        _to_id_refs(value, how)
    elif isinstance(value, str):
        return how.id_map.get(value, value)
    return value


def _list_to_id_refs(
    obj: spdx3.SHACLObject,
    pyname: str,
    items: list[Any],
    how: _Rewrite,
) -> None:
    """Rewrite the list *items* of *obj*'s *pyname* as :func:`_to_id_refs`
    does; a surviving id the rewrite repeats is kept once, at its first
    place."""
    rewritten = False
    for i, item in enumerate(items):
        new = _as_id_ref(item, how)
        if new is not item:
            items[i] = new
            rewritten = True
    if not rewritten:
        return
    survivors = set(how.id_map.values())
    met: set[str] = set()
    kept: list[Any] = []
    for item in items:
        if isinstance(item, str) and item in survivors:
            if item in met:
                continue
            met.add(item)
        kept.append(item)
    if len(kept) != len(items):
        setattr(obj, pyname, kept)


def rewrite_references(
    objects: Iterable[spdx3.SHACLObject],
    id_map: dict[str, str],
    *,
    mapped_only: bool = False,
) -> None:
    """Rewrite every element reference of each of *objects* in place as an
    id string through *id_map* (dropped id -> surviving id), as
    :func:`_to_id_refs` does; a nested object two of them share is
    rewritten once. With *mapped_only*, only one to an id of *id_map*: a
    link to another element follows it when it is renamed later."""
    if mapped_only and not id_map:
        return
    how = _Rewrite(id_map, mapped_only, set())
    for obj in objects:
        _to_id_refs(obj, how)


def _to_id_refs(obj: spdx3.SHACLObject, how: _Rewrite) -> None:
    """Rewrite *obj*'s element references in place as id strings through
    the id map of *how* (dropped id -> surviving id), nested objects with no id
    (``CreationInfo``, ``DictionaryEntry``) included: a reference to an
    element object of the fragment would otherwise be serialised as a second
    copy of it. A string equal to a dropped id (a ``customIdToUri`` value)
    is rewritten too."""
    if id(obj) in how.seen:
        return
    how.seen.add(id(obj))
    for pyname in _class_properties(obj):
        if pyname == "_id":
            continue
        value = getattr(obj, pyname, None)
        if isinstance(value, spdx3.ListProxy):
            _list_to_id_refs(obj, pyname, cast(list[Any], value), how)
            continue
        new = _as_id_ref(value, how)
        if new is not value:
            setattr(obj, pyname, new)


class _MergeIndex:
    """Cumulative unification state across fragments.

    *namespace* (the main document's id) is where a fragment element that
    must be kept apart from a holder of its id gets its new id; without
    one, the id's own namespace."""

    def __init__(
        self, exporter: Spdx3JsonExporter, namespace: str | None = None
    ) -> None:
        self.exporter = exporter
        self.namespace = namespace
        #: The document's Annotations as the current fragment finds them.
        self.annotations = AnnotationsAbout((), (), (), {})
        self.own_objects = tuple(exporter.object_set.objects)
        self.by_hash: dict[tuple[str, str], spdx3.Element] = {}
        self.sources: dict[str, set[str]] = {}
        self.note_source("", exporter.object_set.objects)
        self.structural: dict[type, list[spdx3.SHACLObject]] = {}
        #: The base's models; :meth:`ModelNames.finish` settles their names.
        self.model_names = ModelNames(exporter, exporter.object_set.objects)
        #: The properties of those models that Pitloom generated.
        self.generated = GeneratedValues(self.model_names, exporter.object_set.objects)
        #: Every element a fragment folded into, by object id: the only ones
        #: whose ``not_measured`` provenance a merge can supersede.
        self.folded: dict[int, spdx3.SHACLObject] = {}
        #: The ids of the relationships the document holds before any
        #: fragment: kept first when a fragment restates one (see
        #: :mod:`pitloom.assemble.spdx3._fragments_relationships`).
        self.own_relationships = frozenset(
            require_spdx_id(o)
            for o in exporter.object_set.objects
            if isinstance(o, spdx3.Relationship)
        )
        #: The elements each run record reaches, through every fold and
        #: rename (:class:`~pitloom.assemble.spdx3._run_record_merge.RunReach`).
        self.run_reach = RunReach(exporter.object_set.objects, namespace)
        for obj in sorted(exporter.object_set.objects, key=_canonical_merge_key):
            self._index(obj)

    def _index(self, obj: spdx3.SHACLObject) -> None:
        if isinstance(obj, _HASHABLE_TYPES):
            element = _as_element(obj)
            digest = sha256_of(element)
            if digest:
                self.by_hash.setdefault((type(obj).__name__, digest), element)
        if isinstance(obj, _STRUCTURAL_TYPES):
            self.structural.setdefault(type(obj), []).append(obj)

    def fold(self, survivor: spdx3.SHACLObject, obj: spdx3.SHACLObject) -> None:
        """Fold the fields of *obj* into *survivor*; a base model's fold is
        noted before its generated values are replaced, which reads the note."""
        self.folded.setdefault(id(survivor), survivor)
        skip = self.model_names.record(survivor, obj)
        self.generated.replace(survivor, obj)
        before, incoming = element_hashes(survivor), element_hashes(obj)
        _merge_properties(_as_element(survivor), _as_element(obj), skip)
        self.run_reach.fold(_as_element(survivor), _as_element(obj), before, incoming)

    def finish(self) -> None:
        """Settle what needs every fragment folded: the base models' names
        (:meth:`ModelNames.finish`), then the ``not_measured`` provenance a
        merged value supersedes (:func:`drop_superseded_absences`) on the
        elements a fragment folded into."""
        self.model_names.finish()
        drop_superseded_absences(self.exporter, self.folded.values())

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
        by more sources. A minted id's namespace belongs to its one
        fragment; a pinned id's is shared by every fragment and the base
        that use the registry. A tie keeps *holder*, the earlier."""

        def held_by(obj: spdx3.SHACLObject) -> int:
            spdx_id = str(getattr(obj, "spdxId", "")).partition("#")[0]
            return len(self.sources.get(spdx_id, ()))

        candidate_id = str(getattr(candidate, "spdxId", ""))
        return self.find_by_id(candidate_id) is None and held_by(candidate) > held_by(
            holder
        )

    def promote(
        self, survivor: spdx3.Element, new_id: str, events: _UnificationEvents
    ) -> str:
        """Give the kept *survivor* the id *new_id* (held by no element) and
        point every reference, recorded event and registry record at it;
        return the old id. The old id's recorded registry key moves to
        *new_id* unless *new_id* has one of its own."""
        old_id = require_spdx_id(survivor)
        survivor.spdxId = new_id
        self.exporter.object_set.create_index()
        rewrite_references(self.exporter.object_set.objects, {old_id: new_id})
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

    def keep_apart(self, obj: spdx3.SHACLObject, fragment_ids: set[str]) -> None:
        """Rename *obj*, about to be kept, when an element already holds its
        id (of another type, or of its type with a conflicting digest, see
        :func:`hash_conflict`): never two elements with one id. The new
        id is none of the document's or *fragment_ids*, and joins the
        latter."""
        spdx_id = getattr(obj, "spdxId", None)
        holder = self.find_by_id(spdx_id) if spdx_id else None
        if holder is None:
            return
        namespace = str(spdx_id).partition("#")[0]
        if not isinstance(obj, spdx3.Annotation):  # one keeps its own
            namespace = self.namespace or namespace
        taken = (self.exporter.object_set.obj_by_id, fragment_ids)
        fragment_ids.add(rename_id_clash(_as_element(obj), holder, namespace, *taken))

    def find_by_hash(self, obj: spdx3.Element) -> spdx3.Element | None:
        digest = sha256_of(obj)
        if digest is None:
            return None
        return self.by_hash.get((type(obj).__name__, digest))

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


def _record_unification(
    events: _UnificationEvents,
    survivor_id: str,
    criterion: str,
    dropped_id: str,
    fragment_file: str,
) -> None:
    """Record one unification event under its survivor and criterion."""
    rec = events.setdefault(survivor_id, {}).setdefault(
        criterion, {"unified": set(), "fragments": set()}
    )
    rec["unified"].add(dropped_id)
    rec["fragments"].add(fragment_file)


def _envelope_roots(
    envelopes: list[spdx3.SHACLObject], id_map: dict[str, str]
) -> list[str]:
    """The ids the fragment's own ``SpdxDocument``/``Sbom`` envelopes root,
    through *id_map*, less the envelopes themselves (they are not merged)."""
    envelope_ids = {str(getattr(e, "spdxId", None)) for e in envelopes}
    roots: list[str] = []
    for envelope in envelopes:
        for root in getattr(envelope, "rootElement", None) or []:
            root_id = str(root.spdxId if isinstance(root, spdx3.Element) else root)
            if root_id not in envelope_ids:
                roots.append(id_map.get(root_id, root_id))
    return list(dict.fromkeys(roots))


def _find_survivor(
    obj: spdx3.SHACLObject,
    index: _MergeIndex,
    pending_licenses: dict[tuple[str, str], str],
    id_map: dict[str, str],
) -> tuple[spdx3.SHACLObject | str | None, str]:
    """What *obj* unifies with, and by which criterion: by id (same type
    only, and no conflicting digest), licence key, SHA-256, then structure.
    A ``(None, "")`` result keeps *obj*. A licence survivor is an id (its
    fields are not folded); any other is the object to fold *obj* into.

    An id held with a conflicting digest skips only the id criterion:
    the same bytes elsewhere still unify, else :meth:`_MergeIndex.keep_apart`
    renames *obj* (and warns, so the name check below stays quiet). So does
    an id held by a relationship of other ends (:func:`same_lineage`, those
    of *obj* through *id_map*). An Annotation has a rule of its own
    (:class:`~pitloom.assemble.spdx3._fragments_annotations.AnnotationsAbout`)."""
    spdx_id = getattr(obj, "spdxId", None)
    by_id = index.find_by_id(spdx_id) if spdx_id else None
    if isinstance(obj, spdx3.Annotation):
        held = index.annotations.find(obj)
        return held, "id" if held is not None else ""
    id_conflict = False
    if by_id is not None and type(by_id) is type(obj):
        if hash_conflict(by_id, obj) is None and same_lineage(by_id, obj, id_map):
            return by_id, "id"
        id_conflict = True
    if isinstance(obj, LICENSE_TYPES):
        survivor_id = find_license_survivor(obj, index.exporter, pending_licenses)
        return survivor_id, "license" if survivor_id else ""
    if isinstance(obj, _HASHABLE_TYPES):
        element = _as_element(obj)
        by_hash = index.find_by_hash(element)
        if by_hash is not None:
            return by_hash, "sha256"
        if not id_conflict:
            warn_if_same_name_different_hash(element, index.exporter.object_set)
    if isinstance(obj, _STRUCTURAL_TYPES):
        structural_dup = index.find_structural_duplicate(obj)
        if structural_dup is not None:
            return structural_dup, "structural"
    return None, ""


def _resolve_ids(
    obj: spdx3.SHACLObject,
    survivor: spdx3.SHACLObject | str,
    criterion: str,
    index: _MergeIndex,
    events: _UnificationEvents,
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
    events: _UnificationEvents,
) -> list[str]:
    """Unify and add every top-level element of *fragment_set* into
    *index*'s exporter; return the ids its envelopes root (see
    :func:`_envelope_roots`).

    Two passes: first a survivor for every element, then every element
    reference becomes the survivor's id string, on the elements folded into
    a survivor as on the kept ones, before any fields are folded -- a
    deserialised fragment links its references as objects, the document
    holds ids, and the two must compare equal. A kept element is renamed
    in the first pass (:meth:`_MergeIndex.keep_apart`), so the references
    to it follow; its old id stays the other element's."""
    index.run_reach.open_fragment(fragment_set, fragment_file)
    id_map: dict[str, str] = {}
    folds: list[tuple[spdx3.SHACLObject, spdx3.SHACLObject]] = []
    kept: list[spdx3.SHACLObject] = []
    envelopes: list[spdx3.SHACLObject] = []
    pending_licenses: dict[tuple[str, str], str] = {}

    objects = sorted(fragment_set.objects, key=_canonical_merge_key)
    objects.sort(key=lookup_rank)
    fragment_ids = {
        str(o.spdxId) for o in objects if isinstance(o, spdx3.Element) and o.spdxId
    }
    index.annotations = AnnotationsAbout(
        index.exporter.object_set.objects, objects, index.own_objects, id_map
    )
    for obj in objects:
        if isinstance(obj, _ENVELOPE_TYPES):
            envelopes.append(obj)
            continue
        survivor, criterion = _find_survivor(obj, index, pending_licenses, id_map)
        if survivor is None:
            index.keep_apart(obj, fragment_ids)
            kept.append(obj)
            continue
        survivor_id, dropped_id = _resolve_ids(obj, survivor, criterion, index, events)
        id_map[dropped_id] = survivor_id
        if criterion in ("id", "sha256") and not isinstance(survivor, str):
            folds.append((survivor, obj))
        if criterion in ("license", "sha256"):
            _record_unification(
                events, survivor_id, criterion, dropped_id, fragment_file
            )

    # While each Annotation's subject is still the fragment's own.
    index.model_names.open_fragment(kept, fragment_ids, folds)
    rewrite_references(
        (obj for obj in objects if not isinstance(obj, _ENVELOPE_TYPES)), id_map
    )
    for survivor, obj in folds:
        index.fold(survivor, obj)
    for obj in kept:
        index.register(obj)
    return _envelope_roots(envelopes, id_map)
