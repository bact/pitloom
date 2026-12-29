# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The media type of a model file whose format has one registered with IANA.

The type names what the file's bytes are, so it rests on them alone: on the
signature the recognition saw, or on the reader having opened the file (an
HDF5 file with a userblock has its signature further on). A suffix alone
gives none. A Keras v1 or v2 model is an HDF5 file and gets that type; a
generic container (the ZIP archive of a ``.keras`` or ``.pt`` file) is no
model format and gives none: it is the ``Note`` of the format's claim
(:mod:`pitloom.core.model_format_entry`).

See also: :mod:`pitloom.assemble.spdx3._file_content_type` (the caller).
"""

from __future__ import annotations

from typing import Final

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo
from pitloom.core.claim_entry import claim_entry
from pitloom.core.model_format_entry import format_restated
from pitloom.core.model_format_recognition import BY_SIGNATURE
from pitloom.core.source_path import SourceNames, listed_names

__all__ = [
    "CONTENT_TYPE_KEY",
    "REGISTERED_MEDIA_TYPES",
    "media_type_entry",
    "registered_media_type",
]

#: The provenance key of a file's ``contentType``.
CONTENT_TYPE_KEY: Final = "content_type"

#: The media type IANA lists for a format
#: (https://www.iana.org/assignments/media-types/). A format absent here had
#: none on 2026-12-24.
REGISTERED_MEDIA_TYPES: Final[dict[AiModelFormat, str]] = {
    AiModelFormat.HDF5: "application/vnd.hdfgroup.hdf5",
}


def registered_media_type(info: AiModelFormatInfo) -> str | None:
    """The registered media type of the file *info* is of, by the format its
    bytes were seen to be in; ``None`` when they were not seen or are not
    those of the document's file, the format has no such type, or a library
    caller gave *info* a format that is not the one seen."""
    seen = info.opened_as
    found = info.recognition
    if seen is None and found is not None and found.rule == BY_SIGNATURE:
        seen = found.model_format
    if seen is None or info.other_bytes:
        return None
    if format_restated(info) and info.model_format != seen:
        return None
    return REGISTERED_MEDIA_TYPES.get(seen)


def media_type_entry(
    label: str, container: str | None = None, *, on_disk: bool = False
) -> cm.ClaimText:
    """The provenance entry of a media type the bytes of a model show (a
    :func:`registered_media_type`, or that of any binary file) of the file
    *label* (in *container*, a wheel or a repository, as the model's own
    claims name it): told by its bytes, as its format is. A file *on_disk*
    is named in NFC, with its name as listed when that differs; an archive
    member as its archive states it.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.claim_entry.claim_entry`.
    """
    named = listed_names(label) if on_disk else SourceNames(label)
    return claim_entry(
        cm.Claim(
            field=CONTENT_TYPE_KEY,
            source=cm.SourceRef(
                label=named.label,
                kind=cm.KIND_ARTIFACT_CONTENT,
                container=container,
                listed=named.listed,
            ),
            asserter=cm.SBOM_TOOL,
            method=cm.DERIVED,
            technique=cm.TECHNIQUE_FORMAT_SIGNATURE,
            basis=cm.MEASURED,
        )
    )
