# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The names of the techniques the dependency writers use, from the
registry (:mod:`pitloom.core.claim._techniques`): import them from here
(the package's ``__init__`` is at its size limit).
"""

from __future__ import annotations

from pitloom.core.claim._techniques import (
    TECHNIQUE_BUNDLED_LIBRARY,
    TECHNIQUE_ENVIRONMENT_INSPECTION,
    TECHNIQUE_FILE_NAME_STEM,
    TECHNIQUE_INSTALLED_REQUIREMENT_MATCH,
    TECHNIQUE_LIBRARY_FILE_SUFFIX,
    TECHNIQUE_TEMPLATE_COMPOSITION,
)

__all__ = [
    "TECHNIQUE_BUNDLED_LIBRARY",
    "TECHNIQUE_ENVIRONMENT_INSPECTION",
    "TECHNIQUE_FILE_NAME_STEM",
    "TECHNIQUE_INSTALLED_REQUIREMENT_MATCH",
    "TECHNIQUE_LIBRARY_FILE_SUFFIX",
    "TECHNIQUE_TEMPLATE_COMPOSITION",
]
