# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Merging of pre-generated SPDX 3 fragment files into an SBOM document.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` for internal unification
logic (property merging: :mod:`~pitloom.assemble.spdx3._fragments_props`;
digest conflicts: :mod:`~pitloom.assemble.spdx3._fragments_hashes`; ids:
:mod:`~pitloom.assemble.spdx3._fragments_ids`; licences:
:mod:`~pitloom.assemble.spdx3._fragments_licenses`; a base model's name:
:mod:`~pitloom.assemble.spdx3._fragments_model_names`; the values Pitloom
generated for it: :mod:`~pitloom.assemble.spdx3._fragments_generated`; a
superseded ``not_measured`` entry:
:mod:`~pitloom.assemble.spdx3._fragments_evidence`; an enrichment's base
models: :mod:`~pitloom.assemble.spdx3._fragments_base_stubs`),
:mod:`pitloom.assemble.spdx3._fragments_refs` for the dangling-reference check,
:mod:`pitloom.assemble.spdx3._fragments_relationships` for a relationship
stated twice and :mod:`pitloom.assemble.spdx3._fragments_envelope` for
``loom merge``'s document envelope.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Iterable
from itertools import count
from pathlib import Path

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_base_stubs import join_base_stubs
from pitloom.assemble.spdx3._fragments_errors import (
    FragmentLicenseRangeError,
    FragmentMergeError,
)
from pitloom.assemble.spdx3._fragments_ids import mint_extra_id
from pitloom.assemble.spdx3._fragments_license_ranges import (
    find_license_range_violations,
)
from pitloom.assemble.spdx3._fragments_load import (
    declared_profiles,
    fragment_file,
    shown_fragment,
)
from pitloom.assemble.spdx3._fragments_props import (
    _KEYED_DICT_PROPS,
    _SKIP_MERGE_PROPS,
    _class_properties,
    _is_empty,
    _merge_comment,
    _merge_dictionary_entries,
    _merge_list,
    _merge_properties,
    _merge_scalar,
    _normalize_value,
    _paths_suffix_match,
    _signature,
)
from pitloom.assemble.spdx3._fragments_read import escaped_fragment, read_fragment_set
from pitloom.assemble.spdx3._fragments_reference_types import raise_on_reference_types
from pitloom.assemble.spdx3._fragments_refs import (
    _dangling_refs_for_object,
    _declared_external_ids,
    _endpoint_id,
    _find_dangling_references,
    _find_main_document,
    _is_dangling,
)
from pitloom.assemble.spdx3._fragments_relationships import amend_relationships
from pitloom.assemble.spdx3._fragments_unify import (
    _ENVELOPE_TYPES,
    _HASHABLE_TYPES,
    _STRUCTURAL_TYPES,
    _as_element,
    _canonical_merge_key,
    _merge_fragment_set,
    _MergeIndex,
    _record_unification,
    _UnificationEvents,
)
from pitloom.assemble.spdx3._licensing_profiles import apply_licensing_profiles
from pitloom.assemble.spdx3._run_record_merge import fold_run_records
from pitloom.assemble.spdx3.provenance import build_unification_annotation
from pitloom.core.annotation_id import annotation_id_prefix
from pitloom.core.bool_arguments import checked_bools
from pitloom.core.config import FragmentConfig
from pitloom.core.path_probe import is_missing_errno
from pitloom.export._spdx3_credentials import mask_object_values
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.logging_config import configure_logging
from pitloom.messages import emit
from pitloom.messages.fragments import (
    FRAGMENT_MISSING,
    LOCK_REFERENCES_LINE,
    REFERENCE_NOT_FOUND,
    REFERENCES_LINE,
    REQUIRED_MISSING_LINE,
    FragmentReadError,
    missing_files_text,
    warn_fragment_unread,
    warn_reference_not_found,
    warn_same_document,
)
from pitloom.messages.licences import (
    LICENSE_RELATIONSHIP_FROM_LINE,
    LICENSE_RELATIONSHIP_INVALID,
    LICENSE_RELATIONSHIP_TO_LINE,
)
from pitloom.messages.targets import warn_fragment_not_found

log = logging.getLogger(__name__)

__all__ = [
    "_ENVELOPE_TYPES",
    "_HASHABLE_TYPES",
    "_KEYED_DICT_PROPS",
    "_SKIP_MERGE_PROPS",
    "_STRUCTURAL_TYPES",
    "_MergeIndex",
    "_UnificationEvents",
    "_add_fragment_imports",
    "_add_model_sbom",
    "_as_element",
    "_class_properties",
    "_dangling_refs_for_object",
    "_declared_external_ids",
    "_emit_unification_annotations",
    "_endpoint_id",
    "_find_dangling_references",
    "_find_fragment_document_id",
    "_find_main_document",
    "_fragment_is_missing",
    "_is_dangling",
    "_is_empty",
    "_merge_comment",
    "_merge_dictionary_entries",
    "_merge_fragment_set",
    "_merge_list",
    "_merge_properties",
    "_merge_scalar",
    "_normalize_value",
    "_paths_suffix_match",
    "_raise_on_dangling_references",
    "_record_unification",
    "_signature",
    "_canonical_merge_key",
    "_update_profile_conformance",
    "FragmentLicenseRangeError",
    "FragmentMergeError",
    "fragment_files",
    "merge_fragments",
]


def _fragment_is_missing(fragment_path: Path) -> bool:
    """Return True when *fragment_path* is genuinely absent, matching
    ``Path.exists()``'s own classification -- unlike a bare
    ``Path.exists()`` call, a permission-denied or other real access
    failure is reported as *not* missing (the caller's own read attempt
    then reports that failure accurately) rather than propagating an
    uncaught ``OSError``."""
    try:
        fragment_path.stat()
    except OSError as exc:
        return is_missing_errno(exc)
    return False


def _amend_relationships(exporter: Spdx3JsonExporter, index: _MergeIndex) -> list[str]:
    """Finish *index*, then fold each relationship stated twice, the document's
    own first; return the roots of *index* with a folded id as the one kept."""
    index.finish()
    folded = amend_relationships(exporter, merge=True, own_ids=index.own_relationships)
    index.conflicts.ids.relationships = folded
    return [folded.get(root, root) for root in index.roots]


def _raise_on_dangling_references(
    exporter: Spdx3JsonExporter, unread_lock: str | None = None
) -> None:
    """Log one ``reference-not-found`` ``WARNING:`` per dangling reference
    found by :func:`_find_dangling_references`, in its order, then raise
    :class:`FragmentMergeError` (``reference-not-found``) if any were found
    -- a merge that leaves the graph referentially
    broken must not silently succeed (see the ``sbom-enrich`` skill's
    "Troubleshooting: dangling references" section for the causes this
    guards against, e.g. a stale ``doc_uuid``). *unread_lock* is a lock file
    that the ids of a base SBOM can hold and this document's do not."""
    dangling = _find_dangling_references(exporter)
    for obj_id, prop, target_id in dangling:
        warn_reference_not_found(log, spdx_id=obj_id, prop=prop, reference=target_id)
    if dangling and unread_lock is not None:
        raise FragmentMergeError(
            REFERENCE_NOT_FOUND,
            line=LOCK_REFERENCES_LINE,
            number=len(dangling),
            file=unread_lock,
        )
    if dangling:
        raise FragmentMergeError(
            REFERENCE_NOT_FOUND, line=REFERENCES_LINE, number=len(dangling)
        )


def _raise_on_license_range_violations(exporter: Spdx3JsonExporter) -> None:
    """Log one ``WARNING:`` per end of a ``hasDeclaredLicense`` or
    ``hasConcludedLicense`` relationship of the wrong type, then raise
    :class:`FragmentLicenseRangeError` if any were found: ``from`` must be a
    package, file or snippet, ``to`` an ``AnyLicenseInfo`` or a subclass
    (a ``SimpleLicensingText`` is not one; see
    :mod:`pitloom.assemble.spdx3._fragments_license_ranges`)."""
    violations = find_license_range_violations(exporter)
    for rel_id, end, target_id, _ in violations:
        emit(
            log,
            LICENSE_RELATIONSHIP_INVALID,
            logging.WARNING,
            line=LICENSE_RELATIONSHIP_TO_LINE
            if end == "to"
            else LICENSE_RELATIONSHIP_FROM_LINE,
            name=rel_id,
            target=target_id,
        )
    if violations:
        raise FragmentLicenseRangeError(LICENSE_RELATIONSHIP_INVALID)


def _update_profile_conformance(
    main_doc: spdx3.SpdxDocument,
    exporter: Spdx3JsonExporter,
    fragment_profiles: Iterable[str] = (),
) -> None:
    """Add *fragment_profiles* (what the merged fragments' envelopes
    declared), ``ai``/``dataset`` and the licensing profiles to
    profileConformance when present."""
    conformance = list(main_doc.profileConformance or [])
    conformance.extend(
        p for p in sorted(set(fragment_profiles)) if p not in conformance
    )
    has_ai = any(isinstance(o, spdx3.ai_AIPackage) for o in exporter.object_set.objects)
    has_dataset = any(
        isinstance(o, spdx3.dataset_DatasetPackage) for o in exporter.object_set.objects
    )
    if has_ai and spdx3.ProfileIdentifierType.ai not in conformance:
        conformance.append(spdx3.ProfileIdentifierType.ai)
    if has_dataset and spdx3.ProfileIdentifierType.dataset not in conformance:
        conformance.append(spdx3.ProfileIdentifierType.dataset)
    main_doc.profileConformance = conformance
    apply_licensing_profiles(main_doc, exporter.object_set.objects)


def _find_fragment_document_id(fragment_set: spdx3.SHACLObjectSet) -> str | None:
    """Return the ``spdxId`` of the ``SpdxDocument`` envelope in *fragment_set*."""
    for obj in fragment_set.objects:
        if isinstance(obj, spdx3.SpdxDocument):
            spdx_id = getattr(obj, "spdxId", None)
            if spdx_id:
                return str(spdx_id)
    return None


def _add_fragment_imports(
    main_doc: spdx3.SpdxDocument,
    fragment_imports: list[spdx3.ExternalMap],
) -> None:
    """Populate ``main_doc.import_`` with ``ExternalMap`` entries."""
    if not fragment_imports:
        return
    existing_imports = list(main_doc.import_ or [])
    existing_ids: set[str] = set()
    for item in existing_imports:
        if isinstance(item, spdx3.ExternalMap) and item.externalSpdxId:
            existing_ids.add(item.externalSpdxId)
        elif isinstance(item, str):
            existing_ids.add(item)

    for ext_map in fragment_imports:
        if ext_map.externalSpdxId and ext_map.externalSpdxId not in existing_ids:
            existing_imports.append(ext_map)
            existing_ids.add(ext_map.externalSpdxId)
    main_doc.import_ = existing_imports


def _emit_unification_annotations(
    events: _UnificationEvents,
    main_doc: spdx3.SpdxDocument,
    exporter: Spdx3JsonExporter,
) -> None:
    """Emit one ``unification`` Annotation per (survivor, criterion) in *events*."""
    if not events:
        return
    namespace = main_doc.spdxId
    creation_info = main_doc.creationInfo
    if namespace is None or not isinstance(creation_info, spdx3.CreationInfo):
        return
    existing_ids = set(exporter.object_set.obj_by_id.keys())
    prefix, numbers = annotation_id_prefix("unification"), count(1)
    for survivor_id in sorted(events):
        for criterion in sorted(events[survivor_id]):
            rec = events[survivor_id][criterion]
            exporter.add_annotation(
                build_unification_annotation(
                    subject_spdx_id=survivor_id,
                    criterion=criterion,
                    unified_ids=list(rec["unified"]),
                    fragments=list(rec["fragments"]),
                    creation_info=creation_info,
                    annotation_spdx_id=mint_extra_id(
                        namespace, prefix, existing_ids, numbers=numbers
                    ),
                )
            )


def _add_model_sbom(main_doc: spdx3.SpdxDocument, exporter: Spdx3JsonExporter) -> None:
    """Add a second ``software_Sbom`` rooted at the merged ``ai_AIPackage``."""
    ai_packages = [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.ai_AIPackage)
    ]
    if not ai_packages:
        return

    root_pkg = min(ai_packages, key=require_spdx_id)

    namespace = main_doc.spdxId
    if namespace is None:
        return
    existing_ids = set(exporter.object_set.obj_by_id.keys())
    sbom_id = mint_extra_id(namespace, "Sbom", existing_ids)

    model_sbom = spdx3.software_Sbom(
        spdxId=sbom_id,
        creationInfo=main_doc.creationInfo,
        rootElement=[require_spdx_id(root_pkg)],
    )
    model_sbom.software_sbomType = [spdx3.software_SbomType.build]
    exporter.add_sbom(model_sbom)

    root_elements = list(main_doc.rootElement or [])
    root_elements.append(require_spdx_id(model_sbom))
    main_doc.rootElement = root_elements


def fragment_files(fragments_dir: Path) -> list[str]:
    """The ``*.json`` files directly in *fragments_dir* (``loom merge``'s
    input), as names relative to it, sorted by name: the order they merge
    in, so an earlier name wins a unification."""
    return sorted(
        f.relative_to(fragments_dir).as_posix()
        for f in fragments_dir.glob("*.json")
        if f.is_file()
    )


def _load_fragment(
    fragment_path: Path,
    shown: str | os.PathLike[str],
    required: bool,
    main_doc_id: str | None,
) -> tuple[spdx3.SHACLObjectSet, str | None] | None:
    """The fragment's objects and its ``SpdxDocument`` id; ``None``, after
    one ``WARNING:`` naming it as *shown*, when it is missing
    (``input-not-found/fragment``), unreadable or not one Pitloom can merge
    (``fragment-unreadable``, ``fragment-invalid``: see
    :func:`read_fragment_set`) or the document it would merge into
    (``fragment-unusable``)."""
    if _fragment_is_missing(fragment_path):
        warn_fragment_not_found(log, shown, required=required)
        return None
    try:
        fragment_set = read_fragment_set(fragment_path, file=shown)
    except FragmentReadError as exc:
        warn_fragment_unread(log, shown, exc, required=required)
        return None
    frag_doc_id = _find_fragment_document_id(fragment_set)
    if frag_doc_id is not None and frag_doc_id == main_doc_id:
        warn_same_document(log, shown, frag_doc_id, required=required)
        return None
    escaped = escaped_fragment(fragment_set, shown)
    mask_object_values(escaped)
    return escaped, frag_doc_id


@checked_bools
def merge_fragments(
    project_dir: Path,
    fragments: list[FragmentConfig],
    exporter: Spdx3JsonExporter,
    *,
    adopt_fragment_roots: bool = False,
    unread_lock: str | None = None,
) -> int:
    """Load SPDX 3 JSON-LD fragment files and merge them into the exporter;
    return how many were merged (a missing or unreadable one is not).

    The main document's ``profileConformance`` gains what the merged
    fragments' envelopes declared. With *adopt_fragment_roots*
    (``loom merge``), its ``rootElement`` also gains what those envelopes
    rooted, after unification; a project keeps its own roots. Every root
    goes through the dangling-reference check below.

    A fragment whose ``SpdxDocument`` id is the exporter's own document
    (an earlier SBOM of the same project) is skipped with a ``WARNING:``,
    as a missing one is. An ``ai_AIPackage`` of the exporter's takes the
    name the fragments unifying with it agree on, with one ``INFO:`` (see
    :mod:`pitloom.assemble.spdx3._fragments_model_names`). A
    ``not_measured`` provenance entry of a field the merged element now
    holds goes, with one ``INFO:`` each (see
    :mod:`pitloom.assemble.spdx3._fragments_evidence`). A relationship
    stated twice is amended, not dropped
    (:func:`~pitloom.assemble.spdx3._fragments_relationships.amend_relationships`).

    *unread_lock* names the project's lock file when the caller builds a
    wheel, which reads none: the error of a dangling reference then gives
    that cause.

    A fragment left out is said in one ``WARNING:`` naming it as
    configured (with *adopt_fragment_roots*, the directory *project_dir* as
    the caller spelt it joined with its name).

    Raises :class:`FragmentMergeError` (``fragment-missing``, naming the
    configured paths) if any ``required=True`` fragment
    (see :class:`~pitloom.core.config.FragmentConfig`) is missing, couldn't
    be read or is the document itself, or if the merge leaves the graph
    referentially broken (``reference-not-found``, see
    :func:`_raise_on_dangling_references`), has a licence relationship end of
    the wrong type (see :func:`_raise_on_license_range_violations`) or a
    reference to an element of the wrong type (``reference-type-invalid``, see
    :mod:`pitloom.assemble.spdx3._fragments_reference_types`) -- all but the
    first are skipped when *fragments* is empty or none of it could be
    ingested, since there is then nothing new whose references could be
    wrong.
    """
    configure_logging()
    main_doc = _find_main_document(exporter.object_set)
    main_doc_id = str(main_doc.spdxId) if main_doc and main_doc.spdxId else None
    if fragments:
        mask_object_values(exporter.object_set)
    index = _MergeIndex(exporter, main_doc_id, ties=adopt_fragment_roots)
    events: _UnificationEvents = {}
    fragment_imports: list[spdx3.ExternalMap] = []
    unmet_required: list[str] = []
    profiles: set[str] = set()

    loaded_fragments: list[tuple[FragmentConfig, spdx3.SHACLObjectSet, str | None]] = []
    for frag in fragments:
        loaded = _load_fragment(
            fragment_file(project_dir, frag),
            shown_fragment(project_dir, frag, of_directory=adopt_fragment_roots),
            frag.required,
            main_doc_id,
        )
        if loaded is None:
            if frag.required:
                unmet_required.append(frag.path)
            continue
        # Noted for every fragment before the first merge: which id is
        # registry-pinned must not depend on the order.
        index.note_source(str(fragment_file(project_dir, frag)), loaded[0].objects)
        loaded_fragments.append((frag, *loaded))
    # Before an id folds: a merged SBOM may hold a fragment's id, joined.
    join_base_stubs(exporter.object_set, [part for _, part, _ in loaded_fragments])

    for frag, fragment_set, frag_doc_id in loaded_fragments:
        if frag_doc_id and frag_doc_id not in {
            m.externalSpdxId for m in fragment_imports
        }:
            fragment_imports.append(
                spdx3.ExternalMap(externalSpdxId=frag_doc_id, locationHint=frag.path)
            )
        profiles |= declared_profiles(fragment_set)
        _merge_fragment_set(fragment_set, index, frag.path, events)

    roots = _amend_relationships(exporter, index)

    if main_doc is not None:
        _update_profile_conformance(main_doc, exporter, profiles)
        _add_fragment_imports(main_doc, fragment_imports)
        _emit_unification_annotations(events, main_doc, exporter)
        _add_model_sbom(main_doc, exporter)
        fold_run_records(exporter, index.run_reach)
        roots = index.conflicts.finish(exporter, main_doc, roots)
        if adopt_fragment_roots:
            main_doc.rootElement = sorted({*roots, *(main_doc.rootElement or [])})
    index.owners.say(exporter.object_set.objects, index.conflicts.ids, roots)

    # Checked even when no fragment loaded (a missing required fragment may
    # be the only one), and before the dangling-references raise below: a
    # missing required fragment is usually the root cause of any dangling
    # references (other fragments pointing at elements it was to supply),
    # so report it, not the symptom.
    if unmet_required:
        raise FragmentMergeError(
            FRAGMENT_MISSING,
            line=REQUIRED_MISSING_LINE,
            number=len(unmet_required),
            files=missing_files_text(unmet_required),
        )

    if loaded_fragments:
        _raise_on_dangling_references(exporter, unread_lock)
        _raise_on_license_range_violations(exporter)
        raise_on_reference_types(exporter)
    return len(loaded_fragments)
