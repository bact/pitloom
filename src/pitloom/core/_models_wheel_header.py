# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One file's header and content-type fields, as its ``ProjectFile`` has them.

See also: :mod:`pitloom.core._models_wheel` for the per-file loop that
calls it; :mod:`pitloom.core._models_wheel_types` for the types.
"""

from __future__ import annotations

import posixpath
from typing import BinaryIO

from pitloom.core._models_wheel_types import FileHeaderExtras, FileScanConfig
from pitloom.core.claim import SourceRef
from pitloom.core.project import project_relative_or_fallback


def _resolve_file_header_extras(
    head: bytes,
    file: str,
    distribution_path: str,
    scan_config: FileScanConfig,
    *,
    lfs_pointer: bool = False,
    whole: BinaryIO | None = None,
) -> FileHeaderExtras:
    """The header/content-type fields of *file* (its
    ``physical_path``; a warning names it project-relative), whose bytes are
    *head*, or start with it in the open file *whole*. An
    *lfs_pointer*'s text is not the content: no header is parsed and no
    content type detected, though a config override still applies."""
    named = project_relative_or_fallback(file, distribution_path)
    header = (
        scan_config.parse_header(head, distribution_path, named)
        if scan_config.parse_header and not lfs_pointer
        else None
    )
    content_type: str | None = None
    resolved_method: str | None = None
    override_source: SourceRef | None = None
    if scan_config.detect_content:
        override = None
        if scan_config.content_type_overrides:
            # pylint: disable-next=import-outside-toplevel
            from pitloom.extract._file_headers import resolve_content_type_override

            override = resolve_content_type_override(
                distribution_path, scan_config.content_type_overrides
            )
        if override is not None:
            content_type = override.content_type
            resolved_method = "config_override"
            if override.origin is not None:
                override_source = scan_config.override_sources[override.origin]
        elif not lfs_pointer:
            content_type, resolved_method = scan_config.detect_content(
                head,
                posixpath.basename(file),
                scan_config.content_type_detector,
                scan_config.failures,
                named,
                whole,
            )
    return FileHeaderExtras(
        copyright_text=header.copyright_text if header else None,
        copyright_source=header.copyright_source if header else None,
        file_contributors=header.file_contributors if header else [],
        file_type=header.file_type if header else None,
        spdx_license_identifier=(header.spdx_license_identifier if header else None),
        content_type=content_type,
        content_type_method=resolved_method,
        content_type_source=override_source,
    )
