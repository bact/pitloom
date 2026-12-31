# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "Dynamic project fields"
(``dynamic-fields`` in :data:`~pitloom.messages.TOPIC_TITLES`): their entries
and their lines.

See also: :mod:`pitloom.messages` (the mechanism) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._metadata_dynamic import (
    DYNAMIC_FIELD_NEEDS_BUILD,
    DYNAMIC_FIELD_UNUSABLE,
    FLIT_FAILED_LINE,
    HATCH_FAILED_LINE,
    HATCH_PATTERN_BUILD_LINES,
    PDM_FAILED_LINE,
    PDM_PATTERN_BUILD_LINES,
    PDM_PATTERN_LINE,
    PDM_SOURCE_BUILD_LINES,
    PDM_SOURCE_LINE,
    SDIST_DYNAMIC_LINE,
    VERSION_LINE,
)

__all__ = [
    "DYNAMIC_FIELD_NEEDS_BUILD",
    "DYNAMIC_FIELD_UNUSABLE",
    "FLIT_FAILED_LINE",
    "HATCH_FAILED_LINE",
    "HATCH_PATTERN_BUILD_LINES",
    "PDM_FAILED_LINE",
    "PDM_PATTERN_BUILD_LINES",
    "PDM_PATTERN_LINE",
    "PDM_SOURCE_BUILD_LINES",
    "PDM_SOURCE_LINE",
    "SDIST_DYNAMIC_LINE",
    "VERSION_LINE",
]
