# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The names of the techniques the model readers and the dependency
writers write, from the one registry
(:mod:`pitloom.core.claim._techniques`), for a caller outside
:mod:`pitloom.core.claim` (the package's ``__init__`` is at its size
limit).

See also: :mod:`pitloom.core.claim` (the other technique names).
"""

from __future__ import annotations

from pitloom.core.claim._techniques import (
    TECHNIQUE_BUNDLED_LIBRARY,
    TECHNIQUE_ENVIRONMENT_INSPECTION,
    TECHNIQUE_FILE_NAME_STEM,
    TECHNIQUE_FORMAT_IMPLIED,
    TECHNIQUE_IDENTIFIER_COMPOSITION,
    TECHNIQUE_INSTALLED_REQUIREMENT_MATCH,
    TECHNIQUE_LABEL_SUMMARY,
    TECHNIQUE_LIBRARY_FILE_SUFFIX,
    TECHNIQUE_TEMPLATE_COMPOSITION,
)

__all__ = [
    "GENERATED_TECHNIQUES",
    "TECHNIQUE_BUNDLED_LIBRARY",
    "TECHNIQUE_ENVIRONMENT_INSPECTION",
    "TECHNIQUE_FILE_NAME_STEM",
    "TECHNIQUE_FORMAT_IMPLIED",
    "TECHNIQUE_IDENTIFIER_COMPOSITION",
    "TECHNIQUE_INSTALLED_REQUIREMENT_MATCH",
    "TECHNIQUE_LABEL_SUMMARY",
    "TECHNIQUE_LIBRARY_FILE_SUFFIX",
    "TECHNIQUE_TEMPLATE_COMPOSITION",
]

#: The techniques of a claim for a value Pitloom made from a file's own
#: format (the labels of a model, the kind of a model) rather than read
#: from it. A fragment's value for the same property replaces it.
GENERATED_TECHNIQUES = frozenset({TECHNIQUE_LABEL_SUMMARY, TECHNIQUE_FORMAT_IMPLIED})
