# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "Libraries"
(``libraries`` in :data:`~pitloom.messages.TOPIC_TITLES`): their
entries and their lines.

See also: :mod:`pitloom.messages` (the mechanism),
:mod:`pitloom.messages.models` (the AI models a library reads) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._hook import (
    HATCHLING_TOO_OLD_LINE,
    HATCHLING_VERSION_UNKNOWN_LINE,
    LIBRARY_UNUSABLE_HATCHLING,
)
from pitloom.messages._model_stub import (
    LIBRARY_API_LINE,
    LIBRARY_MISSING,
    LIBRARY_MISSING_WARNING_LINE,
    LIBRARY_UNUSABLE,
    LIBRARY_UNUSABLE_CONTENT_LINE,
    LIBRARY_UNUSABLE_FILES_LINE,
)

__all__ = [
    "HATCHLING_TOO_OLD_LINE",
    "HATCHLING_VERSION_UNKNOWN_LINE",
    "LIBRARY_API_LINE",
    "LIBRARY_MISSING",
    "LIBRARY_MISSING_WARNING_LINE",
    "LIBRARY_UNUSABLE",
    "LIBRARY_UNUSABLE_CONTENT_LINE",
    "LIBRARY_UNUSABLE_FILES_LINE",
    "LIBRARY_UNUSABLE_HATCHLING",
]
