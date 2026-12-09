# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance entry of the name shown for a model.

See also: :mod:`pitloom.core.ai_metadata` (whose
:meth:`~pitloom.core.ai_metadata.AiModelMetadata.resolve_name` applies it)
and :mod:`pitloom.core.model_name_cap` (the cut).
"""

from __future__ import annotations

from pitloom.core import claim as cm
from pitloom.core.claim.text_edit import cut_claim_text
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.model_name_cap import MODEL_NAME_CUT_NOTE
from pitloom.core.provenance import provenance_segment

__all__ = ["cut_name_entry", "stem_name_entry"]

#: The technique of a name made from the stem of a file's name.
_TECHNIQUE_FILE_NAME_STEM = "file-name-stem"


def stem_name_entry(label: str, container: str | None) -> cm.ClaimText:
    """The entry of a name Pitloom made from the stem of the model file's
    name: ``sbom-tool``, ``synthesized``, ``file-name-stem``, ``inferred``;
    its source the name of the file *label* (``artifact-name``) in
    *container*, what holds the file (``None``: nothing known)."""
    source = cm.SourceRef(label=label, kind=cm.KIND_ARTIFACT_NAME, container=container)
    return claim_entry(
        cm.Claim(
            field="name",
            source=source,
            asserter=cm.SBOM_TOOL,
            method=cm.SYNTHESIZED,
            technique=_TECHNIQUE_FILE_NAME_STEM,
            basis=cm.INFERRED,
        )
    )


def cut_name_entry(entry: str) -> str:
    """*entry*, the entry of a name shown cut: a claim string with ``cut``
    as the last step of its ``Change``, an entry of today's form with
    ``Note:`` :data:`~pitloom.core.model_name_cap.MODEL_NAME_CUT_NOTE`."""
    if isinstance(entry, cm.ClaimText):
        return cut_claim_text(entry)
    return provenance_segment(entry, "Note", MODEL_NAME_CUT_NOTE)
