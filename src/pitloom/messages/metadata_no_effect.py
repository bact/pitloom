# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The family of the message reference page "Metadata with no effect"
(``metadata-no-effect`` in :data:`~pitloom.messages.TOPIC_TITLES`): its
entries and their lines.

See also: :mod:`pitloom.messages.metadata` (the other families of project
metadata), :mod:`pitloom.messages` (the mechanism) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._metadata_dynamic import (
    DECLARED_EMPTY_LINE,
    METADATA_NO_EFFECT,
    METADATA_NO_EFFECT_EMPTY,
    PIP_OPTIONS_LINE,
    POETRY_BACKEND_LINE,
    POETRY_TABLE_LINE,
)
from pitloom.messages._metadata_placeholder import (
    LICENCE_PASSED_OVER_LINE,
    LICENCE_PLACEHOLDER_FOR_TEXT_LINE,
    LICENCE_PLACEHOLDER_LINE,
    LICENCE_PLACEHOLDER_SDIST_LINE,
    METADATA_NO_EFFECT_CALLER_LICENSE,
    METADATA_NO_EFFECT_NO_LICENSE_NAMED,
    METADATA_NO_EFFECT_PLACEHOLDER,
    PACKAGE_LICENCE_PASSED_OVER_LINE,
)

__all__ = [
    "DECLARED_EMPTY_LINE",
    "LICENCE_PASSED_OVER_LINE",
    "LICENCE_PLACEHOLDER_FOR_TEXT_LINE",
    "LICENCE_PLACEHOLDER_LINE",
    "LICENCE_PLACEHOLDER_SDIST_LINE",
    "METADATA_NO_EFFECT",
    "METADATA_NO_EFFECT_CALLER_LICENSE",
    "METADATA_NO_EFFECT_EMPTY",
    "METADATA_NO_EFFECT_NO_LICENSE_NAMED",
    "METADATA_NO_EFFECT_PLACEHOLDER",
    "PACKAGE_LICENCE_PASSED_OVER_LINE",
    "PIP_OPTIONS_LINE",
    "POETRY_BACKEND_LINE",
    "POETRY_TABLE_LINE",
]
