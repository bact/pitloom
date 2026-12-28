# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence a project's own files give it when its metadata states none."""

from __future__ import annotations

from collections.abc import Sequence

from pitloom.core.project import ProjectMetadata
from pitloom.extract._license import apply_in_package_license
from pitloom.extract._license_detect import LicenseCandidate


def first_file_licence(
    candidates: Sequence[LicenseCandidate],
) -> tuple[str, str] | None:
    """The licence and its entry that *candidates* give a project of silent
    metadata, by the one call every project reader makes; ``None`` for none."""
    metadata = ProjectMetadata(name="p")
    apply_in_package_license(metadata, candidates, "p")
    if metadata.license_name is None:
        return None
    return metadata.license_name, metadata.provenance["license"]
