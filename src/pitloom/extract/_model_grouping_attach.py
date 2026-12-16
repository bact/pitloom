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
    SERIALISATION_NOT_LISTED_LINE,
    SERIALISATIONS_LISTED_LINE,
)

if TYPE_CHECKING:
    from pitloom.extract.scan_candidates import ModelCandidate

__all__ = ["GROUPED_FIELD", "attach_planned"]

# The grouping's: its lines are the rule's.
log = logging.getLogger("pitloom.extract._model_grouping")

#: The field of a primary's entry that states its other serialisations are
#: files of its model: the judgement "these files are one model".
GROUPED_FIELD: Final = "other_serialisation"


def attach_planned(
    meta: AiModelMetadata, candidate: ModelCandidate, plan: ScanPlan
) -> None:
    """Record on *meta*, the entry of *candidate*, its other serialisations
    that *plan* lists under it, files, model directories and a container in
    its own directory (each file measured, its format kept), sorted with
    its other member files by role then name, with the claim that they
    are one model (:data:`GROUPED_FIELD`), and say so in one ``INFO:``;
    nothing for a candidate with none. A directory whose listing met a
    problem is not listed, said in its own ``INFO:``."""
    key = key_of(candidate)
    others = plan.grouping.attached.get(key, ())
    if not others and key not in plan.directories and not plan.containers_of(key):
        return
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
    record_claim(meta.provenance, _grouped_claim(meta.format_info))
    emit(
        log,
        SERIALISATION_AMBIGUOUS,
        logging.INFO,
        line=SERIALISATIONS_LISTED_LINE,
        file=candidate.physical_path,
        number=len(formats),
        formats=sorted(set(formats)),
    )


def _grouped_claim(info: AiModelFormatInfo) -> cm.Claim:
    """The claim that the other serialisations listed under a primary are
    files of its model: a judgement of Pitloom's own, from the folder the
    primary lies in (a model's ``config.json`` beside it), which no source
    states. Its source is the primary's file by its name
    (``artifact-name``), as the name made from its stem has: where the
    file lies is what the judgement is made from."""
    source = cm.SourceRef(
        label=info.source_label or info.file_name or "",
        kind=cm.KIND_ARTIFACT_NAME,
        container=info.container,
        listed=info.source_listed,
    )
    return cm.Claim(
        field=GROUPED_FIELD,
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
    *candidate*, each with its files; one whose listing met a problem is
    left out, said in one ``INFO:`` naming why."""
    key = key_of(candidate)
    found: list[tuple[DirectoryCandidate, list[MemberFile]]] = []
    for directory, (listed, problem) in [
        *((d, directory_serialisation_files(d)) for d in plan.directories.get(key, ())),
        *((c, container_serialisation_files(c)) for c in plan.containers_of(key)),
    ]:
        if problem is None:
            found.append((directory, listed))
            continue
        emit(
            log,
            SERIALISATION_AMBIGUOUS,
            logging.INFO,
            line=SERIALISATION_NOT_LISTED_LINE,
            file=directory.physical_path,
            files=candidate.physical_path,
            why=problem,
        )
    return found
