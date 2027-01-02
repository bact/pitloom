# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The family of the message reference page "Licence conflicts"
(``licence-conflicts`` in :data:`~pitloom.messages.TOPIC_TITLES`): its
entries and their lines.

See also: :mod:`pitloom.messages.licences` (the other licence families),
:mod:`pitloom.messages` (the mechanism) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._dependency_licences import OPEN_LICENCE_OF, OPEN_LICENCES
from pitloom.messages._license_conflict import (
    CONFLICT_DIFFERS_LINE,
    CONFLICT_LINE,
    LICENSE_CONFLICT,
    PACKAGE_CONFLICT_DIFFERS_LINE,
    PACKAGE_CONFLICT_LINE,
)
from pitloom.messages._license_file_conflict import (
    CONCLUSION_DROPPED_LINE,
    CONCLUSION_REFUSED_LINE,
    FILE_DIFFERS_LINE,
    FILES_DIFFER_LINE,
    LICENSE_FILE_CONFLICT,
    LICENSE_FRAGMENT_CONFLICT,
    PACKAGE_FILE_DIFFERS_LINE,
    PACKAGE_FILES_DIFFER_LINE,
)

__all__ = [
    "OPEN_LICENCES",
    "OPEN_LICENCE_OF",
    "CONCLUSION_DROPPED_LINE",
    "CONCLUSION_REFUSED_LINE",
    "CONFLICT_DIFFERS_LINE",
    "CONFLICT_LINE",
    "FILES_DIFFER_LINE",
    "FILE_DIFFERS_LINE",
    "LICENSE_CONFLICT",
    "LICENSE_FILE_CONFLICT",
    "LICENSE_FRAGMENT_CONFLICT",
    "PACKAGE_CONFLICT_DIFFERS_LINE",
    "PACKAGE_CONFLICT_LINE",
    "PACKAGE_FILES_DIFFER_LINE",
    "PACKAGE_FILE_DIFFERS_LINE",
]
