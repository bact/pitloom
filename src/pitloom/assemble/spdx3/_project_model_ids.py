# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The id each model of a project has in the project's SBOM, found without
building the SBOM: for an enrichment fragment, which names one of them.

See also: :func:`pitloom.assemble.spdx3.document.build` (the ids of the SBOM
itself, settled in the same order from the same parts) and
:mod:`pitloom.assemble._model_in_project` (which model a file is).
"""

from __future__ import annotations

from pitloom.assemble.spdx3._ai_batches import settled_model_ids
from pitloom.assemble.spdx3._ai_registry_hits import resolve_ai_model_entity_hits
from pitloom.assemble.spdx3._document_file_hits import resolve_file_hits
from pitloom.assemble.spdx3._reserved_ids import model_dataset_keys, reserve_held_ids
from pitloom.core.document import DocumentModel
from pitloom.core.iri import doc_namespace, iri_segment
from pitloom.core.models import _clear_doc_counters
from pitloom.core.unkept_params import mask_value
from pitloom.id_registry import IdRegistry, IdRegistrySession

__all__ = ["project_model_ids", "unlisted_model_id"]


def project_model_ids(
    doc: DocumentModel, doc_uuid: str, registry: IdRegistry | None
) -> list[str]:
    """The ``ai_AIPackage`` id of each of *doc*'s models, in their order, in
    the SBOM of *doc* under *doc_uuid* made with *registry*. The counters of
    *doc_uuid* are cleared before and after, so a later mint starts anew."""
    _clear_doc_counters(doc_uuid)
    session = IdRegistrySession(registry)
    files = resolve_file_hits(doc, session)
    hits = resolve_ai_model_entity_hits(
        doc.ai_models, session, doc.project.files, keys=files.keys, prefix=files.prefix
    )
    reserve_held_ids(
        doc.project.name,
        doc_uuid,
        session,
        unlooked=model_dataset_keys(doc.ai_models),
    )
    ids = settled_model_ids(doc.ai_models, hits.ids, doc.project.name, doc_uuid)
    _clear_doc_counters(doc_uuid)
    return [spdx_id for spdx_id in ids if spdx_id is not None]


def unlisted_model_id(name: str, doc_name: str, doc_uuid: str) -> str:
    """The id for a model *name* that the project of *doc_name* and *doc_uuid*
    does not list: one no element of its SBOM has, as ids are numbered from 1.
    The SBOM can hold a package of that name that is another model, a base
    model above all; a fragment of this one is refused by the merge."""
    segment = iri_segment(mask_value(f"AIPackage-{name}"))
    return f"{doc_namespace(doc_name, doc_uuid)}#{segment}-0"
