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

from pathlib import PurePosixPath
from typing import Final, Protocol

from pitloom.core import claim as cm
from pitloom.core.claim.technique_names import TECHNIQUE_FILE_NAME_STEM
from pitloom.core.claim.text_edit import cut_claim_text
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.model_name_cap import MODEL_NAME_CUT_NOTE
from pitloom.core.provenance import provenance_segment

__all__ = [
    "RENAMED_NOTE",
    "cut_name_entry",
    "file_name_entry",
    "renamed_note",
    "stem_name_entry",
]

#: The ``Note`` of a claim made from the file's name when that name is not
#: its source's (a force-include renames the file in the distribution).
RENAMED_NOTE: Final = "named %s in the distribution"


# pylint: disable-next=too-few-public-methods
class _NamedFile(Protocol):
    """What of :class:`pitloom.core.ai_metadata.AiModelFormatInfo` names
    its file as a source."""

    file_name: str | None
    source_label: str | None
    source_listed: str | None
    container: str | None


def renamed_note(info: _NamedFile) -> str | None:
    """The ``Note`` naming *info*'s file name, the name a claim was made
    from, when its source's label names the file otherwise
    (:data:`RENAMED_NOTE`); ``None`` when it does not."""
    label = info.source_label
    if (
        label is not None
        and info.file_name
        and PurePosixPath(label).name != info.file_name
    ):
        return RENAMED_NOTE % info.file_name
    return None


def file_name_entry(info: _NamedFile) -> cm.ClaimText:
    """:func:`stem_name_entry` of the file *info* is of: by its source
    label (its path inside what holds it, or its NFC name on disk), else
    by its file name; the name made from is in ``Note`` when the label
    names the file otherwise (:func:`renamed_note`)."""
    label = info.source_label or info.file_name or ""
    return stem_name_entry(
        label, info.container, info.source_listed, note=renamed_note(info)
    )


def stem_name_entry(
    label: str,
    container: str | None,
    listed: str | None = None,
    *,
    note: str | None = None,
) -> cm.ClaimText:
    """The entry of a name Pitloom made from the stem of the model file's
    name: ``sbom-tool``, ``synthesized``, ``file-name-stem``, ``inferred``;
    its source the name of the file *label* (``artifact-name``) in
    *container*, what holds the file (``None``: nothing known), *listed*
    its name as its directory lists it, when that differs; *note* its
    ``Note``."""
    source = cm.SourceRef(
        label=label, kind=cm.KIND_ARTIFACT_NAME, container=container, listed=listed
    )
    return claim_entry(
        cm.Claim(
            field="name",
            source=source,
            asserter=cm.SBOM_TOOL,
            method=cm.SYNTHESIZED,
            technique=TECHNIQUE_FILE_NAME_STEM,
            basis=cm.INFERRED,
            note=note,
        )
    )


def cut_name_entry(entry: str) -> str:
    """*entry*, the entry of a name shown cut: a claim string with ``cut``
    as the last step of its ``Change``, an entry of today's form with
    ``Note:`` :data:`~pitloom.core.model_name_cap.MODEL_NAME_CUT_NOTE`."""
    if isinstance(entry, cm.ClaimText):
        return cut_claim_text(entry)
    return provenance_segment(entry, "Note", MODEL_NAME_CUT_NOTE)
