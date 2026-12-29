# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one ``contentType`` of a ``software_File`` and its provenance entry.

The first that gives a value wins:

1. a matching ``[[tool.pitloom.content-type.override]]`` (the configuration
   author's own assertion);
2. for a model's own file, the media type registered for its format
   (:mod:`pitloom.core.model_media_type`), content type detection on or off;
3. what the detector found, when detection is on (for a text type of a binary
   model, what its signature shows).

See also: :mod:`pitloom.assemble.spdx3._document_files` (the caller),
:mod:`pitloom.assemble.spdx3._file_header_claims` (the header's claims).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final, NamedTuple

from pitloom.assemble.spdx3._file_header_claims import file_source
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim.technique_names import (
    TECHNIQUE_CONTENT_TYPE,
    TECHNIQUE_FILE_EXTENSION,
)
from pitloom.core.claim_entry import claim_entry
from pitloom.core.installed_tool import installed_version, versioned_tool
from pitloom.core.invocation import caller_claim
from pitloom.core.model_media_type import (
    CONTENT_TYPE_KEY,
    media_type_entry,
    registered_media_type,
)
from pitloom.core.project import ProjectFile
from pitloom.extract._file_headers import FORMAT_SIGNATURE_METHOD

__all__ = ["ModelMediaType", "file_content_type", "model_media_types"]

#: The ``content_type_method`` of a configured override.
_OVERRIDE: Final = "config_override"
#: The ``content_type_method`` of a type Magika told, and its package.
_MAGIKA: Final = "magika"


def _magika_tool() -> str:
    """The ``Tool`` of a type Magika told: ``magika <version>``, its name
    alone when the version cannot be read."""
    found = installed_version(_MAGIKA)
    return _MAGIKA if found is None else versioned_tool(_MAGIKA, found)


class ModelMediaType(NamedTuple):
    """The registered media type of a model's own file, and the wheel or
    repository its claims say holds it."""

    media_type: str
    container: str | None = None


def model_media_types(
    ai_models: Iterable[AiModelMetadata],
) -> dict[str, ModelMediaType]:
    """The registered media type of the own file of each of *ai_models* that
    has one, by its distribution path."""
    found: dict[str, ModelMediaType] = {}
    for model in ai_models:
        path = model.format_info.file_path_relative
        media_type = registered_media_type(model.format_info)
        if path and media_type is not None:
            found[path] = ModelMediaType(media_type, model.format_info.container)
    return found


def _override_claim(package_file: ProjectFile) -> cm.Claim:
    """The claim of a configured override: the SBOM author's own, found in
    the configuration file, or made by the library caller that built the
    override."""
    if package_file.content_type_source is None:
        return caller_claim(CONTENT_TYPE_KEY)
    return cm.Claim(
        field=CONTENT_TYPE_KEY,
        source=package_file.content_type_source,
        asserter=cm.SBOM_AUTHOR,
        basis=cm.DECLARED,
    )


def _detected_claim(package_file: ProjectFile, label: str) -> cm.Claim:
    """The claim of a type Pitloom told itself: matched to the content by
    Magika, else looked up from the file name's extension."""
    by_magika = package_file.content_type_method == _MAGIKA
    return cm.Claim(
        field=CONTENT_TYPE_KEY,
        source=file_source(
            package_file,
            label,
            cm.KIND_ARTIFACT_CONTENT if by_magika else cm.KIND_ARTIFACT_NAME,
        ),
        asserter=cm.SBOM_TOOL,
        method=cm.MATCHED if by_magika else cm.SYNTHESIZED,
        technique=TECHNIQUE_CONTENT_TYPE if by_magika else TECHNIQUE_FILE_EXTENSION,
        tool=_magika_tool() if by_magika else None,
        basis=cm.DETECTED if by_magika else cm.INFERRED,
    )


def file_content_type(
    package_file: ProjectFile, label: str, registered: ModelMediaType | None
) -> tuple[str, cm.ClaimText] | None:
    """The ``contentType`` of *package_file*, named *label* in provenance,
    and that value's entry; *registered* is the media type of the model it
    is the file of. ``None`` when nothing gives one."""
    override = package_file.content_type_method == _OVERRIDE
    if registered is not None and not override:
        return registered.media_type, media_type_entry(
            label, registered.container, on_disk=package_file.on_disk
        )
    if not package_file.content_type:
        return None
    if package_file.content_type_method == FORMAT_SIGNATURE_METHOD:
        return package_file.content_type, media_type_entry(
            label, on_disk=package_file.on_disk
        )
    claim = (
        _override_claim(package_file)
        if override
        else _detected_claim(package_file, label)
    )
    return package_file.content_type, claim_entry(claim)
