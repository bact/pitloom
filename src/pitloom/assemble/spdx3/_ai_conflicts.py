# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Write the conflicts of a model's base models, and of its relation to
each, as ``conflict/2`` Annotations on its package, the one step of every
assembler (:func:`add_base_model_conflicts`).

See also: :mod:`pitloom.core.base_model_conflict` (the records),
:mod:`pitloom.assemble.spdx3._conflict_written` (a record as written) and
:mod:`pitloom.assemble.spdx3._document_conflicts` (a project's metadata).
"""

from __future__ import annotations

from collections.abc import Mapping

from pitloom.assemble.spdx3._ai_package import _LineageContext
from pitloom.assemble.spdx3._conflict_written import (
    as_written,
    with_agrees,
    with_note,
    with_rule,
)
from pitloom.assemble.spdx3._display_text import StatementEscapes
from pitloom.assemble.spdx3.provenance import (
    CONFLICT_ID_PREFIX,
    build_conflict_record_annotation,
)
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_conflict import base_model_conflicts
from pitloom.core.models import generate_spdx_id

__all__ = ["add_base_model_conflicts"]


# pylint: disable-next=too-many-arguments
def add_base_model_conflicts(
    from_id: str,
    own_key: str,
    ai_model: AiModelMetadata,
    ctx: _LineageContext,
    entries: Mapping[str, str],
    *,
    escapes: StatementEscapes | None = None,
) -> dict[str, str]:
    """Add to the document of *ctx* an Annotation on *ai_model*'s package
    *from_id* (whose name compares as *own_key*) for each conflict of its
    base models, after its lineage is drawn; return the package's
    provenance *entries*, each claim a record chose with its rule, one
    every source agrees with, for which there is no record, with who does,
    and the relations to a base model not linked to in a ``Note``."""
    ruled = dict(entries)
    found = base_model_conflicts(ai_model, own_key)
    for claim in found.agreed:
        if claim.field in ruled:
            ruled[claim.field] = with_agrees(ruled[claim.field], claim)
    for claim, note in found.unlinked:
        ruled[claim.field] = with_note(ruled.get(claim.field, ""), claim, note)
    for held in found.records:
        record = as_written(held)
        ctx.exporter.add_annotation(
            build_conflict_record_annotation(
                from_id,
                record,
                ctx.creation_info,
                generate_spdx_id(
                    CONFLICT_ID_PREFIX, doc_name=ctx.doc_name, doc_uuid=ctx.doc_uuid
                ),
                escapes=escapes,
            )
        )
        if record.field in ruled:
            ruled[record.field] = with_rule(ruled[record.field], record)
    return ruled
