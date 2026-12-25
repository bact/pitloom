# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of what a file's own header states about it (its copyright
text, type and contributors), for that file's ``software_File``.

Each is the originator's statement, ``declared``, found in the file's own
bytes (kind ``artifact-content``) at the tag that states it. A copyright
line with no tag has no location: it was picked out as a line of that shape
(``parsed``, ``copyright-lines``).

See also: :mod:`pitloom.assemble.spdx3._document_files` (the caller),
:mod:`pitloom.assemble.spdx3._file_content_type` (``contentType``) and
:mod:`pitloom.extract._file_headers` (the reader).
"""

from __future__ import annotations

from typing import Final

from pitloom.core import claim as cm
from pitloom.core.claim.technique_names import TECHNIQUE_COPYRIGHT_LINES
from pitloom.core.legacy_entry import claim_entry
from pitloom.core.project import ProjectFile
from pitloom.core.source_path import SourceNames, listed_names

__all__ = ["LICENSE_TAG", "file_header_entries", "file_source"]

#: The header tag a file states its own licence with, and the location of
#: that claim.
LICENSE_TAG: Final = "SPDX-License-Identifier"

#: The :attr:`~pitloom.core.project.ProjectFile.copyright_source` of a tag.
_BY_TAG: Final = "spdx_tag"


def file_source(
    package_file: ProjectFile,
    label: str,
    kind: cm.SourceKind,
    location: str | None = None,
) -> cm.SourceRef:
    """*package_file*, named *label*, as the source of a claim on its own
    element: a file on disk in NFC, with its name as listed when that
    differs; any other as its archive or build states it."""
    names = listed_names(label) if package_file.on_disk else SourceNames(label)
    return cm.SourceRef(
        label=names.label, kind=kind, location=location, listed=names.listed
    )


def file_header_entries(package_file: ProjectFile, label: str) -> dict[str, str]:
    """The provenance entry of each field the header of *package_file*,
    named *label*, states, by its key."""

    def stated(field: str, tag: str | None) -> cm.ClaimText:
        return claim_entry(
            cm.Claim(
                field=field,
                source=file_source(package_file, label, cm.KIND_ARTIFACT_CONTENT, tag),
                asserter=cm.ORIGINATOR,
                method=cm.PARSED if tag is None else None,
                technique=TECHNIQUE_COPYRIGHT_LINES if tag is None else None,
                basis=cm.DECLARED,
            )
        )

    entries: dict[str, str] = {}
    if package_file.copyright_text:
        tagged = package_file.copyright_source == _BY_TAG
        tag = "SPDX-FileCopyrightText" if tagged else None
        entries["copyright_text"] = stated("copyright_text", tag)
    if package_file.file_type:
        entries["file_type"] = stated("file_type", "SPDX-FileType")
    if package_file.file_contributors:
        entries["file_contributor"] = stated("file_contributor", "SPDX-FileContributor")
    if package_file.spdx_license_identifier:
        entries[cm.LICENSE_FIELD] = stated(cm.LICENSE_FIELD, LICENSE_TAG)
    return entries
