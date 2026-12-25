# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Referential-integrity check for a merged SPDX 3 graph: which
``Relationship``/``Annotation`` endpoints and collection roots resolve to
nothing.

An endpoint resolves when it is an object in the graph, an id declared
external by the main document's ``import_``, or a named individual of the
SPDX 3 model (``NoAssertionElement``, ``NoAssertionLicense``, ...), which
is defined by the specification and never has an element of its own.

See also: :mod:`pitloom.assemble.spdx3.fragments` (the merge, which
re-exports the helpers here).
"""

from __future__ import annotations

import inspect
import logging
from collections.abc import Callable, Container, Mapping

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_errors import FragmentMergeError
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.messages.fragments import (
    REFERENCE_NOT_FOUND,
    REFERENCES_LINE,
    warn_reference_not_found,
)

log = logging.getLogger(__name__)


def _named_individual_ids() -> frozenset[str]:
    """The IRI of every named individual of an SPDX 3 ``Element`` class,
    read from the bindings. Enumeration values (``HashAlgorithm.sha256``
    ...) are not elements and cannot be an endpoint."""
    ids: set[str] = set()
    for _, cls in inspect.getmembers(spdx3, inspect.isclass):
        if issubclass(cls, spdx3.Element):
            ids.update(getattr(cls, "NAMED_INDIVIDUALS", {}).values())
    return frozenset(ids)


#: Deserialising compact (``"NoAssertionElement"``) or full-IRI JSON gives
#: the full IRI, so the full IRI is the only form an endpoint takes.
NAMED_INDIVIDUAL_IDS = _named_individual_ids()


def _endpoint_id(value: str | spdx3.Element | None) -> str | None:
    """Return a ``Relationship`` endpoint's id."""
    if value is None or isinstance(value, str):
        return value
    return str(value.spdxId) if value.spdxId else None


def same_lineage(
    held: spdx3.SHACLObject,
    obj: spdx3.SHACLObject,
    id_map: Mapping[str, str],
    held_id: Callable[[str], str],
) -> bool:
    """Whether *held* and *obj*, two elements of one id, can be one: always,
    but for two relationships of which either is a ``descendantOf`` and
    whose type or ends (*obj*'s through *id_map*, *held*'s through
    *held_id*, as it may name an id dropped since) differ. Folded, their
    ``to`` would be a union: a derivation stated of one base model would be
    stated of both."""
    if not (
        isinstance(held, spdx3.Relationship) and isinstance(obj, spdx3.Relationship)
    ):
        return True
    types = {held.relationshipType, obj.relationshipType}
    if spdx3.RelationshipType.descendantOf not in types:
        return True

    def ends(rel: spdx3.Relationship) -> list[frozenset[str]]:
        ids = [str(_endpoint_id(end)) for end in (rel.from_, *rel.to)]
        kept = [id_map.get(i, i) if rel is obj else held_id(i) for i in ids]
        return [frozenset(kept[:1]), frozenset(kept[1:])]

    return len(types) == 1 and ends(held) == ends(obj)


def of_moved_source(
    held: spdx3.SHACLObject,
    obj: spdx3.SHACLObject,
    moved: Container[str],
    id_map: Mapping[str, str],
    held_id: Callable[[str], str],
) -> bool:
    """Whether *obj*, a relationship of a fragment, is from an element that is
    not the one *held*, the document's of its id, is from, because the two had
    one id: *moved* are the ids such elements of the fragment have now.
    Folded, what *obj* states of its own element would be lost. *id_map* and
    *held_id*: as for :func:`same_lineage`."""
    if not (
        isinstance(held, spdx3.Relationship) and isinstance(obj, spdx3.Relationship)
    ):
        return False
    source = _endpoint_id(obj.from_) or ""
    source = id_map.get(source, source)
    return source in moved and source != held_id(_endpoint_id(held.from_) or "")


def _find_dangling_references(
    exporter: Spdx3JsonExporter,
) -> list[tuple[str, str, str]]:
    """Return ``(referencing element id, property name, missing target id)``
    for every ``Relationship``/``Annotation`` endpoint, collection
    ``rootElement`` and in-namespace ``customIdToUri`` value that doesn't
    resolve to an object present in *exporter*'s merged graph, and isn't
    a legitimate external reference either (an id declared via the main
    document's own ``import_`` -- see
    :func:`pitloom.assemble.spdx3.fragments._add_fragment_imports`) or a
    named individual of the SPDX 3 model. Sorted, so the same graph gives
    the same list whatever order its objects are held in.

    Catches, among other causes, a fragment merged against a stale base
    SBOM -- e.g. one generated before a Pitloom upgrade changed file
    discovery for this project's backend (see
    :func:`pitloom.assemble._model_enrich.doc_identity_of`'s
    docstring): the fragment's element references were minted against a
    ``doc_uuid`` the current base document no longer uses, so they land
    in the merged graph pointing at nothing.
    """
    known_ids = set(exporter.object_set.obj_by_id.keys())
    external_ids = _declared_external_ids(exporter.object_set)
    namespace = _document_namespace(exporter)  # once: it scans the graph
    dangling: list[tuple[str, str, str]] = []
    for obj in exporter.object_set.objects:
        dangling.extend(_dangling_refs_for_object(obj, known_ids, external_ids))
        dangling.extend(_dangling_custom_ids(obj, known_ids, namespace))
    # The graph is a set: sorted, the lines come in one order on every run.
    return sorted(dangling)


def _document_namespace(exporter: Spdx3JsonExporter) -> str | None:
    """The prefix of the main document's own element ids (its id, less any
    fragment, and ``#``), or ``None`` without a document."""
    main_doc = _find_main_document(exporter.object_set)
    spdx_id = str(main_doc.spdxId or "") if main_doc else ""
    return spdx_id.split("#", 1)[0] + "#" if spdx_id else None


def _dangling_custom_ids(
    obj: spdx3.SHACLObject, known_ids: set[str], namespace: str | None
) -> list[tuple[str, str, str]]:
    """A ``LicenseExpression``'s ``customIdToUri`` values in this document's
    own namespace that resolve to nothing; a value elsewhere is an external
    licence URI, not checked."""
    if namespace is None or not isinstance(
        obj, spdx3.simplelicensing_LicenseExpression
    ):
        return []
    obj_id = str(obj.spdxId or "<unknown>")
    targets = [
        str(entry.value)
        for entry in obj.simplelicensing_customIdToUri
        if isinstance(entry, spdx3.DictionaryEntry) and entry.value
    ]
    return [
        (obj_id, "simplelicensing_customIdToUri", target)
        for target in targets
        if target.startswith(namespace) and target not in known_ids
    ]


def _declared_external_ids(object_set: spdx3.SHACLObjectSet) -> set[str]:
    """Ids declared as legitimate external references via the main
    document's own ``import_`` (``ExternalMap.externalSpdxId``)."""
    main_doc = _find_main_document(object_set)
    if main_doc is None:
        return set()
    return {
        ext_map.externalSpdxId
        for ext_map in (main_doc.import_ or [])
        if isinstance(ext_map, spdx3.ExternalMap) and ext_map.externalSpdxId
    }


def _dangling_refs_for_object(
    obj: spdx3.SHACLObject, known_ids: set[str], external_ids: set[str]
) -> list[tuple[str, str, str]]:
    """Dangling ``(referencing id, property name, missing target id)``
    entries for one ``Relationship``'s or ``Annotation``'s endpoints, or
    one collection's (``SpdxDocument``, ``Sbom``) ``rootElement``."""
    obj_id = str(getattr(obj, "spdxId", None) or "<unknown>")
    found: list[tuple[str, str, str]] = []
    if isinstance(obj, spdx3.ElementCollection):
        for root in obj.rootElement:
            root_id = _endpoint_id(root)
            if _is_dangling(root_id, known_ids, external_ids):
                found.append((obj_id, "rootElement", root_id or ""))
    elif isinstance(obj, spdx3.Relationship):
        from_id = _endpoint_id(obj.from_)
        if _is_dangling(from_id, known_ids, external_ids):
            found.append((obj_id, "from", from_id or ""))
        for to in obj.to:
            to_id = _endpoint_id(to)
            if _is_dangling(to_id, known_ids, external_ids):
                found.append((obj_id, "to", to_id or ""))
    elif isinstance(obj, spdx3.Annotation):
        subject_id = _endpoint_id(obj.subject)
        if _is_dangling(subject_id, known_ids, external_ids):
            found.append((obj_id, "subject", subject_id or ""))
    return found


def _is_dangling(
    endpoint_id: str | None, known_ids: set[str], external_ids: set[str]
) -> bool:
    """Whether *endpoint_id* resolves to neither a known local object nor
    a declared external reference, nor a named individual of the SPDX 3
    model -- i.e. is genuinely dangling."""
    return (
        endpoint_id is not None
        and endpoint_id not in known_ids
        and endpoint_id not in external_ids
        and endpoint_id not in NAMED_INDIVIDUAL_IDS
    )


def _find_main_document(object_set: spdx3.SHACLObjectSet) -> spdx3.SpdxDocument | None:
    for obj in object_set.objects:
        if isinstance(obj, spdx3.SpdxDocument):
            return obj
    return None


def _raise_on_dangling_references(exporter: Spdx3JsonExporter) -> None:
    """Log one ``reference-not-found`` ``WARNING:`` per dangling reference
    found by :func:`_find_dangling_references`, in its order, then raise
    :class:`FragmentMergeError` (``reference-not-found``) if any were found
    -- a merge that leaves the graph referentially
    broken must not silently succeed (see the ``sbom-enrich`` skill's
    "Troubleshooting: dangling references" section for the causes this
    guards against, e.g. a stale ``doc_uuid``)."""
    dangling = _find_dangling_references(exporter)
    for obj_id, prop, target_id in dangling:
        warn_reference_not_found(log, spdx_id=obj_id, prop=prop, reference=target_id)
    if dangling:
        raise FragmentMergeError(
            REFERENCE_NOT_FOUND, line=REFERENCES_LINE, number=len(dangling)
        )
