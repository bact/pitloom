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
none             the library caller that states it (``caller``):
                 ``sbom-author``, ``declared``
                 (:func:`~pitloom.core.invocation.caller_claim`)
===============  ======================================================

A name-decided format whose bytes were seen to open a generic container
(a ZIP archive, a pickle) says so in ``Note``: the bytes show the
container, never the format. So does one whose deciding name is not that
of its source (a Git URL clone's ``assets/m.bin`` a force-include puts in
the distribution as ``m.onnx``): the name that decided is in ``Note``; as
does a format its bytes told under that name only
(:attr:`~pitloom.core.model_format_recognition.FormatRecognition.name_needed`).
Such a format's ``Note`` also always names the suffix that admitted it
(:data:`SUFFIX_NOTE`), renamed or not; a format whose bytes are told under
any name (TensorFlow Lite) has none.

See also: :mod:`pitloom.core.model_name_entry` (the name made from the
file name, whose source it names alike) and
:mod:`pitloom.assemble.spdx3._ai_package` (the caller).
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Final, Protocol

from pitloom.core import claim as cm
from pitloom.core._ai_model_format import AiModelFormat
from pitloom.core.claim.technique_names import (
    TECHNIQUE_CONVENTIONAL_FILE_NAME,
    TECHNIQUE_FILE_EXTENSION,
)
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.model_format_recognition import (
    BY_FILE_NAME,
    BY_MARKER,
    BY_SIGNATURE,
    BY_SUFFIX,
    FormatRecognition,
)
from pitloom.core.model_keys import MODEL_FORMAT_KEY
from pitloom.core.model_name_entry import renamed_note

__all__ = [
    "CONTAINER_NOTE",
    "SUFFIX_NOTE",
    "format_claim",
    "format_entries",
    "format_restated",
    "is_readers_format_claim",
]

#: The ``Note`` of a format a name decided, whose bytes open a container.
CONTAINER_NOTE: Final = "its bytes open a %s"
#: The ``Note`` of a format its bytes told under its suffix only, the
#: suffix in lower case, so one format gives one ``Note`` whatever the
#: file name's case.
SUFFIX_NOTE: Final = "admitted by its %s suffix"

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
    read_format: AiModelFormat | None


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


def _joined(*notes: str | None) -> str | None:
    """The *notes* given, in order, joined by ``"; "``; ``None`` when none
    is."""
    return "; ".join(note for note in notes if note) or None


def _name_note(info: _RecognisedFile, found: FormatRecognition) -> str | None:
    """The ``Note`` of a format *found* by a name: the name that decided
    when the source's label names the file otherwise
    (:func:`~pitloom.core.model_name_entry.renamed_note`), then the
    container its bytes open; ``None`` when neither applies."""
    container = None if found.container is None else CONTAINER_NOTE % found.container
    return _joined(renamed_note(info), container)


def _signature_note(info: _RecognisedFile, found: FormatRecognition) -> str | None:
    """The ``Note`` of a format *found* by its bytes: for one told under its
    name only (``name_needed``), the name that took part when the source's
    label names the file otherwise, then the suffix that admitted it
    (:data:`SUFFIX_NOTE`); ``None`` for any other."""
    if not found.name_needed:
        return None
    suffix = PurePosixPath(info.file_name or "").suffix.lower()
    return _joined(renamed_note(info), SUFFIX_NOTE % suffix if suffix else None)


def format_restated(info: _RecognisedFile) -> bool:
    """Whether a library caller gave *info* another format than the one it
    had when Pitloom read the file
    (:attr:`~pitloom.core.ai_metadata.AiModelFormatInfo.read_format`)."""
    return info.read_format not in (None, info.model_format)


def is_readers_format_claim(claim: cm.Claim) -> bool:
    """Whether *claim*, of a format, is the one a reader of Pitloom records
    (:func:`~pitloom.extract.ai_model._content_claims.measured_claim`): that
    Pitloom measured it by the signature in the file. Its source is not
    compared: the scan names the file again by its place."""
    measured = cm.Claim(
        field=claim.field,
        source=claim.source,
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=cm.TECHNIQUE_FORMAT_SIGNATURE,
        basis=cm.MEASURED,
    )
    return claim == measured


def format_claim(info: _RecognisedFile) -> cm.Claim | None:
    """The claim of *info*'s format, by how it was recognised
    (:attr:`~pitloom.core.ai_metadata.AiModelFormatInfo.recognition`);
    a library caller's, when Pitloom recognised none and *info* holds one
    (every route of Pitloom's own records how it recognised a format), or
    holds another than Pitloom left (:func:`format_restated`);
    ``None`` when *info* holds none, or Pitloom recognised another than it
    holds (a reader that tells a finer format records that claim itself)."""
    found = info.recognition
    if found is None or format_restated(info):
        if info.model_format == AiModelFormat.UNKNOWN:
            return None
        return caller_claim(MODEL_FORMAT_KEY)
    if found.model_format != info.model_format:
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
            note=_signature_note(info, found),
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
    (:data:`~pitloom.core.model_keys.MODEL_FORMAT_KEY`), when it has a
    claim (:func:`format_claim`); empty otherwise.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.claim_entry`.
    """
    claim = format_claim(info)
    return {} if claim is None else {MODEL_FORMAT_KEY: claim_entry(claim)}
