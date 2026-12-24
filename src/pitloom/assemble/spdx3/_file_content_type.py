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
3. what the detector found, when detection is on.

See also: :mod:`pitloom.assemble.spdx3._document_files` (the caller).
"""

from __future__ import annotations

from collections.abc import Iterable
from functools import lru_cache
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version
from typing import NamedTuple

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.model_media_type import media_type_entry, registered_media_type
from pitloom.core.project import ProjectFile
from pitloom.core.provenance import provenance_segment, provenance_source

__all__ = ["ModelMediaType", "file_content_type", "model_media_types"]

#: The ``content_type_method`` of a configured override.
_OVERRIDE = "config_override"


@lru_cache(maxsize=1)
def _magika_version() -> str:
    """Best-effort ``magika`` package version for the ``detected``-role
    provenance ``Tool:`` segment. Falls back to ``"unknown"`` if the
    version can't be resolved -- shouldn't happen in practice, since
    ``content_type_method == "magika"`` is only ever set after ``magika``
    actually ran successfully earlier in this same process.

    Cached for process lifetime -- the installed version can't change
    mid-process, and this is called once per file whose content type was
    magika-detected, same rationale as ``_get_magika()`` in
    :mod:`pitloom.extract._file_headers`.
    """
    try:
        return _pkg_version("magika")
    except PackageNotFoundError:
        return "unknown"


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


def file_content_type(
    package_file: ProjectFile, label: str, registered: ModelMediaType | None
) -> tuple[str, str] | None:
    """The ``contentType`` of *package_file*, named *label* in provenance,
    and that value's entry; *registered* is the media type of the model it
    is the file of. ``None`` when nothing gives one."""
    method = package_file.content_type_method
    if registered is not None and method != _OVERRIDE:
        return registered.media_type, media_type_entry(
            label, registered.container, on_disk=package_file.on_disk
        )
    if not package_file.content_type:
        return None
    source = provenance_source(label)
    if method == _OVERRIDE:
        entry = provenance_segment(source, "Role", "sbomAuthorSupplied")
    elif method == "magika":
        entry = provenance_segment(
            provenance_segment(source, "Method", "magika_content_detection"),
            "Tool",
            f"magika=={_magika_version()}",
        )
    else:
        entry = provenance_segment(source, "Method", "extension_guess")
    return package_file.content_type, entry
