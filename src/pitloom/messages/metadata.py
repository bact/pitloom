# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "Project metadata"
(``metadata`` in :data:`~pitloom.messages.TOPIC_TITLES`): their entries,
their lines and the helpers that say them.

See also: :mod:`pitloom.messages.metadata_no_effect` (what is declared and has no
effect), :mod:`pitloom.messages` (the mechanism) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._field_tables import METADATA_USE
from pitloom.messages._installed_package import (
    INSTALLED_METADATA_AMBIGUOUS_PACKAGE,
    INSTALLED_METADATA_UNUSABLE_PACKAGE,
    METADATA_ABSENT,
    METADATA_NO_NAME,
    METADATA_NOT_UTF8,
    METADATA_OVER_CAP,
    METADATA_REFUSED,
)
from pitloom.messages._installed_package_say import (
    warn_dependency_metadata_other_name,
    warn_dependency_metadata_unread,
    warn_dependency_record_refused,
    warn_other_copy,
    warn_package_left_out,
)
from pitloom.messages._metadata_dynamic import (
    CANDIDATES_LINE,
    EMBED_PROJECT_LINE,
    INSTALLED_LINE,
    INSTALLED_METADATA_AMBIGUOUS,
    INSTALLED_METADATA_UNUSABLE,
    INSTALLED_NAME_UNREAD_LINE,
    INSTALLED_NO_NAME_LINE,
    METADATA_CONFLICT,
    NO_MARKER_LINE,
    OTHER_NAME_LINE,
    PACKAGE_TWO_STATEMENTS_LINE,
    SDIST_MANIFEST_LINE,
    SETUP_CFG_KEPT_LINE,
    SETUP_PY_KEPT_LINE,
    TWO_STATEMENTS_LINE,
)
from pitloom.messages._metadata_placeholder import (
    PROJECT_VERSION_MISSING,
    VERSION_PLACEHOLDER_LINE,
)
from pitloom.messages._metadata_read import (
    CFG_PERCENT_LINE,
    DIRECTIVE_ATTR_LINE,
    DIRECTIVE_NOT_FILE_LINE,
    KEYWORD_BLANK_LINE,
    KEYWORD_COMPUTED_LINE,
    KEYWORD_DIFFERS_LINE,
    KEYWORD_DIFFERS_UNKNOWN_LINE,
    KEYWORD_NOT_LITERAL_LINE,
    KEYWORD_UNPACKED_LINE,
    KEYWORD_UNREAD_LINE,
    LISTED_NO_FILE_LINE,
    LISTED_NOT_FOUND_LINE,
    METADATA_INVALID,
    METADATA_INVALID_KEPT,
    METADATA_MALFORMED,
    NO_TABLE_NAME_LINE,
    NUMBER_LINE,
    POETRY_NAME_LINE,
    PROJECT_LINE,
    PROJECT_NAME_MISSING,
    PROJECT_NO_NAME_LINE,
    PROJECT_WARNED_LINE,
    PROJECT_WARNED_REFUSED_LINE,
    PYPROJECT_NAME_LINE,
    PYTHON_LIMIT_LINE,
    PYTHON_LINE,
    SETUP_CFG_NAME_LINE,
    SETUP_PY_NAME_LINE,
    SETUPTOOLS_NAME_LINE,
    TYPE_ERROR_LINE,
    TYPE_LINE,
)
from pitloom.messages._metadata_say import relay_coded_warning

__all__ = [
    "CANDIDATES_LINE",
    "CFG_PERCENT_LINE",
    "DIRECTIVE_ATTR_LINE",
    "DIRECTIVE_NOT_FILE_LINE",
    "EMBED_PROJECT_LINE",
    "INSTALLED_LINE",
    "INSTALLED_METADATA_AMBIGUOUS",
    "INSTALLED_METADATA_AMBIGUOUS_PACKAGE",
    "INSTALLED_METADATA_UNUSABLE",
    "INSTALLED_METADATA_UNUSABLE_PACKAGE",
    "INSTALLED_NAME_UNREAD_LINE",
    "INSTALLED_NO_NAME_LINE",
    "KEYWORD_BLANK_LINE",
    "KEYWORD_COMPUTED_LINE",
    "KEYWORD_DIFFERS_LINE",
    "KEYWORD_DIFFERS_UNKNOWN_LINE",
    "KEYWORD_NOT_LITERAL_LINE",
    "KEYWORD_UNPACKED_LINE",
    "KEYWORD_UNREAD_LINE",
    "LISTED_NOT_FOUND_LINE",
    "LISTED_NO_FILE_LINE",
    "METADATA_ABSENT",
    "METADATA_CONFLICT",
    "METADATA_INVALID",
    "METADATA_INVALID_KEPT",
    "METADATA_MALFORMED",
    "METADATA_NOT_UTF8",
    "METADATA_OVER_CAP",
    "METADATA_NO_NAME",
    "METADATA_REFUSED",
    "METADATA_USE",
    "NO_MARKER_LINE",
    "NUMBER_LINE",
    "OTHER_NAME_LINE",
    "PACKAGE_TWO_STATEMENTS_LINE",
    "POETRY_NAME_LINE",
    "PROJECT_LINE",
    "NO_TABLE_NAME_LINE",
    "PROJECT_NAME_MISSING",
    "PROJECT_NO_NAME_LINE",
    "PROJECT_VERSION_MISSING",
    "PROJECT_WARNED_LINE",
    "PROJECT_WARNED_REFUSED_LINE",
    "PYPROJECT_NAME_LINE",
    "PYTHON_LIMIT_LINE",
    "PYTHON_LINE",
    "SDIST_MANIFEST_LINE",
    "SETUPTOOLS_NAME_LINE",
    "SETUP_CFG_KEPT_LINE",
    "SETUP_CFG_NAME_LINE",
    "SETUP_PY_KEPT_LINE",
    "SETUP_PY_NAME_LINE",
    "TWO_STATEMENTS_LINE",
    "TYPE_ERROR_LINE",
    "TYPE_LINE",
    "VERSION_PLACEHOLDER_LINE",
    "relay_coded_warning",
    "warn_dependency_metadata_other_name",
    "warn_dependency_metadata_unread",
    "warn_dependency_record_refused",
    "warn_other_copy",
    "warn_package_left_out",
]
