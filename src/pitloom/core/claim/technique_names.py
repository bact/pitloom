# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The names of the ``synthesized`` techniques the model readers write,
from the one registry (:mod:`pitloom.core.claim._techniques`), for a
caller outside :mod:`pitloom.core.claim`.

See also: :mod:`pitloom.core.claim` (the other technique names).
"""

from __future__ import annotations

from pitloom.core.claim._techniques import (
    TECHNIQUE_FILE_NAME_STEM,
    TECHNIQUE_FORMAT_IMPLIED,
    TECHNIQUE_IDENTIFIER_COMPOSITION,
    TECHNIQUE_LABEL_SUMMARY,
)

__all__ = [
    "GENERATED_TECHNIQUES",
    "TECHNIQUE_FILE_NAME_STEM",
    "TECHNIQUE_FORMAT_IMPLIED",
    "TECHNIQUE_IDENTIFIER_COMPOSITION",
    "TECHNIQUE_LABEL_SUMMARY",
]

#: The techniques of a claim for a value Pitloom made from a file's own
#: format (the labels of a model, the kind of a model) rather than read
#: from it. A fragment's value for the same property replaces it.
GENERATED_TECHNIQUES = frozenset({TECHNIQUE_LABEL_SUMMARY, TECHNIQUE_FORMAT_IMPLIED})
