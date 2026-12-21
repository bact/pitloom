# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A primary's other serialisations recorded on its entry: the files,
model directories and container a scan's plan lists under it
(:func:`attach_planned`), and the one claim that they are one model.

Which files are one model is a judgement Pitloom makes from where they lie
(:mod:`pitloom.extract._model_grouping`, the rule): it can be wrong, so the
primary's entry holds a claim of it (:data:`GROUPED_FIELD`: ``sbom-tool``,
``synthesized``, ``same-folder-grouping``, ``inferred``). The files of a
model directory are a listing, no judgement, and have none.

See also: :mod:`pitloom.assemble.spdx3._ai_member_files` (the SPDX mapping
of the files).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelFormatInfo, AiModelMetadata
from pitloom.core.claim.technique_names import TECHNIQUE_SAME_FOLDER_GROUPING
from pitloom.core.legacy_entry import record_claim
from pitloom.core.model_member import MemberFile
from pitloom.extract._model_directory import (
    DirectoryCandidate,
    container_serialisation_files,
    directory_serialisation_files,
)
from pitloom.extract._model_grouping import ScanPlan, key_of
from pitloom.extract._unread_entry import serialisation_files
from pitloom.messages import emit
from pitloom.messages.model_formats import (
    SERIALISATION_AMBIGUOUS,
    SERIALISATIONS_LISTED_LINE,
)

if TYPE_CHECKING:
    from pitloom.extract.scan_candidates import ModelCandidate

__all__ = ["GROUPED_FIELD", "attach_planned", "grouping_claim"]

# The grouping's: its lines are the rule's.
log = logging.getLogger("pitloom.extract._model_grouping")

#: The field of a primary's entry that states its other serialisations are
#: files of its model: the judgement "these files are one model".
GROUPED_FIELD: Final = "other_serialization"


def attach_planned(
    meta: AiModelMetadata, candidate: ModelCandidate, plan: ScanPlan
) -> None:
    """Record on *meta*, the entry of *candidate*, its other serialisations
    that *plan* lists under it, files, model directories and a container in
    its own directory (each file measured, its format kept), sorted with
    its other member files by role then name, with the claim that they
    are one model (:data:`GROUPED_FIELD`), and say so in one ``INFO:``;
    nothing for a candidate with none. A directory is listed as one that
    is a model of its own is: what its listing read, each cap or problem
    said by the listing."""
    key = key_of(candidate)
    others = plan.grouping.attached.get(key, ())
    files = list(meta.member_files)
    for other in others:
        files.extend(serialisation_files(plan.candidates[other], plan.formats[other]))
    formats = [str(plan.formats[other]) for other in others]
    for directory, listed in _listed_directories(candidate, plan):
        files.extend(listed)
        formats.append(str(directory.model_format))
    if not formats:
        return
    meta.member_files = sorted(files, key=lambda f: (f.role, f.name))
    record_claim(meta.provenance, grouping_claim(meta.format_info, GROUPED_FIELD))
    emit(
        log,
        SERIALISATION_AMBIGUOUS,
        logging.INFO,
        line=SERIALISATIONS_LISTED_LINE,
        file=candidate.physical_path,
        number=len(formats),
        formats=sorted(set(formats)),
    )


def grouping_claim(info: AiModelFormatInfo, field: str) -> cm.Claim:
    """The claim, under *field*, that model files are one model: a
    judgement of Pitloom's own, from the folder the file of *info* lies in
    (a model's ``config.json`` beside it), which no source states. Its
    source is that file by its name (``artifact-name``), as the name made
    from its stem has: where the file lies is what the judgement is made
    from. The one claim of a primary's other serialisations
    (:data:`GROUPED_FIELD`) and of a variant
    (:data:`~pitloom.extract._model_variants.VARIANT_FIELD`)."""
    source = cm.SourceRef(
        label=info.source_label or info.file_name or "",
        kind=cm.KIND_ARTIFACT_NAME,
        container=info.container,
        listed=info.source_listed,
    )
    return cm.Claim(
        field=field,
        source=source,
        asserter=cm.SBOM_TOOL,
        method=cm.SYNTHESIZED,
        technique=TECHNIQUE_SAME_FOLDER_GROUPING,
        basis=cm.INFERRED,
    )


def _listed_directories(
    candidate: ModelCandidate, plan: ScanPlan
) -> list[tuple[DirectoryCandidate, list[MemberFile]]]:
    """The model directories and the container that *plan* lists under
    *candidate*, each with its files as its listing gave them."""
    key = key_of(candidate)
    return [
        *((d, directory_serialisation_files(d)) for d in plan.directories.get(key, ())),
        *((c, container_serialisation_files(c)) for c in plan.containers_of(key)),
    ]
