# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim of a model file's format: how Pitloom recognised it, from the
recognition the scan or the reader's dispatch carried with the model
(:class:`~pitloom.core.model_format_recognition.FormatRecognition`). No
file is read here.

===============  ======================================================
Rule             Claim
===============  ======================================================
``signature``    the file (``artifact-content``): ``sbom-tool``,
                 ``derived``, ``format-signature``, ``measured``
``marker``       the directory (``artifact-content``), ``Location`` the
                 marker file: as ``signature``
``suffix``       the file's name (``artifact-name``): ``sbom-tool``,
                 ``synthesized``, ``file-extension``, ``inferred``
``file-name``    as ``suffix``, technique ``conventional-file-name``
===============  ======================================================

A name-decided format whose bytes were seen to open a generic container
(a ZIP archive, a pickle) says so in ``Note``: the bytes show the
container, never the format. So does one whose deciding name is not that
of its source (a Git URL clone's ``assets/m.bin`` a force-include puts in
the distribution as ``m.onnx``): the name that decided is in ``Note``; as
does a format its bytes told under that name only
(:attr:`~pitloom.core.model_format_recognition.FormatRecognition.name_needed`).

See also: :mod:`pitloom.core.model_name_entry` (the name made from the
file name, whose source it names alike) and
:mod:`pitloom.assemble.spdx3._ai_package` (the caller).
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Protocol

from pitloom.core import claim as cm
from pitloom.core._ai_model_format import AiModelFormat
from pitloom.core.claim.technique_names import (
    TECHNIQUE_CONVENTIONAL_FILE_NAME,
    TECHNIQUE_FILE_EXTENSION,
)
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.model_format_recognition import (
    BY_FILE_NAME,
    BY_MARKER,
    BY_SIGNATURE,
    BY_SUFFIX,
    FormatRecognition,
)
from pitloom.core.model_keys import MODEL_FORMAT_KEY

__all__ = ["CONTAINER_NOTE", "RENAMED_NOTE", "format_claim", "format_entries"]

#: The ``Note`` of a format a name decided, whose bytes open a container.
CONTAINER_NOTE = "its bytes open a %s"
#: The ``Note`` of a format a name decided that is not its source's name.
RENAMED_NOTE = "named %s in the distribution"

#: The technique of each rule a name decides.
_NAME_TECHNIQUES = {
    BY_SUFFIX: TECHNIQUE_FILE_EXTENSION,
    BY_FILE_NAME: TECHNIQUE_CONVENTIONAL_FILE_NAME,
}


# pylint: disable-next=too-few-public-methods
class _RecognisedFile(Protocol):
    """What of :class:`pitloom.core.ai_metadata.AiModelFormatInfo` the
    claim of its format is made from."""

    file_name: str | None
    source_label: str | None
    source_listed: str | None
    container: str | None
    model_format: AiModelFormat
    recognition: FormatRecognition | None


def _source(
    info: _RecognisedFile, kind: cm.SourceKind, location: str | None = None
) -> cm.SourceRef:
    """The file or directory *info* is of, as its other claims name it: by
    its source label (its path inside what holds it, or its NFC name on
    disk), else its name; in its container, with its listed name."""
    return cm.SourceRef(
        label=info.source_label or info.file_name or "",
        kind=kind,
        container=info.container,
        listed=info.source_listed,
        location=location,
    )


def _renamed_note(info: _RecognisedFile) -> str | None:
    """The name that took part in deciding the format, when the source's
    label names the file otherwise; ``None`` when it does not."""
    label = info.source_label
    if (
        label is not None
        and info.file_name
        and PurePosixPath(label).name != info.file_name
    ):
        return RENAMED_NOTE % info.file_name
    return None


def _name_note(info: _RecognisedFile, found: FormatRecognition) -> str | None:
    """The ``Note`` of a format *found* by a name: the name that decided
    when the source's label names the file otherwise
    (:func:`_renamed_note`), then the container its bytes open; ``None``
    when neither applies."""
    notes = [_renamed_note(info)]
    if found.container is not None:
        notes.append(CONTAINER_NOTE % found.container)
    return "; ".join(note for note in notes if note) or None


def format_claim(info: _RecognisedFile) -> cm.Claim | None:
    """The claim of *info*'s format, by how it was recognised
    (:attr:`~pitloom.core.ai_metadata.AiModelFormatInfo.recognition`);
    ``None`` when Pitloom recognised none, or recognised another format
    than the one *info* holds (a reader that tells a finer format records
    that claim itself)."""
    found = info.recognition
    if found is None or found.model_format != info.model_format:
        return None
    if found.rule in (BY_SIGNATURE, BY_MARKER):
        location = found.marker if found.rule == BY_MARKER else None
        return cm.Claim(
            field=MODEL_FORMAT_KEY,
            source=_source(info, cm.KIND_ARTIFACT_CONTENT, location),
            asserter=cm.SBOM_TOOL,
            method=cm.DERIVED,
            technique=cm.TECHNIQUE_FORMAT_SIGNATURE,
            basis=cm.MEASURED,
            note=_renamed_note(info) if found.name_needed else None,
        )
    return cm.Claim(
        field=MODEL_FORMAT_KEY,
        source=_source(info, cm.KIND_ARTIFACT_NAME),
        asserter=cm.SBOM_TOOL,
        method=cm.SYNTHESIZED,
        technique=_NAME_TECHNIQUES[found.rule],
        basis=cm.INFERRED,
        note=_name_note(info, found),
    )


def format_entries(info: _RecognisedFile) -> dict[str, cm.ClaimText]:
    """The provenance entry of *info*'s format under its key
    (:data:`~pitloom.core.model_keys.MODEL_FORMAT_KEY`), when Pitloom
    recognised it (:func:`format_claim`); empty otherwise.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claim_entry`.
    """
    claim = format_claim(info)
    return {} if claim is None else {MODEL_FORMAT_KEY: claim_entry(claim)}
