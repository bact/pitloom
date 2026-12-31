# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "Licences"
(``licences`` in :data:`~pitloom.messages.TOPIC_TITLES`): their
entries, their lines and the helpers that say them.

See also: :mod:`pitloom.messages.licence_conflicts`,
:mod:`pitloom.messages` (the mechanism) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._license_db import (
    DB_MISSING_INFO_LINE,
    DB_MISSING_LINE,
    DB_UNUSABLE_LINE,
    LICENSE_DB_MISSING,
    LICENSE_DB_UNUSABLE,
)
from pitloom.messages._license_expression import (
    AMBIGUOUS_FIELD_LINE,
    AMBIGUOUS_LINE,
    AMBIGUOUS_PASSED_LINE,
    LICENSE_AMBIGUOUS,
    LICENSE_NOTICE,
    LICENSE_SEVERAL_TEXTS,
    NOTICE_BLOCKS_LINE,
    NOTICE_LINE,
    SEVERAL_TEXTS_BLOCKS_LINE,
    SEVERAL_TEXTS_LINE,
)
from pitloom.messages._license_family import (
    DATASET_FAMILY_LINE,
    LICENSE_FAMILY,
    PROJECT_FAMILY_LINE,
)
from pitloom.messages._license_family_say import say_dataset_family, say_project_family
from pitloom.messages._license_file_read import (
    LICENSE_CUSTOM_TEXT,
    LICENSE_CUSTOM_TEXT_BLOCKS_LINE,
    LICENSE_CUSTOM_TEXT_BLOCKS_OPEN_LINE,
    LICENSE_CUSTOM_TEXT_CONCLUDED_LINE,
    LICENSE_CUSTOM_TEXT_LINE,
    LICENSE_FILE_AS_ANOTHER,
    LICENSE_FILE_AS_STATED,
    LICENSE_FILE_BESIDE_MODEL,
    LICENSE_FILE_NAMES_LICENSES,
    LICENSE_FILE_NAMES_LICENSES_OPEN,
    LICENSE_FILE_NO_LICENSE,
    LICENSE_FILE_NOT_TEXT,
    LICENSE_FILE_PLACEHOLDER,
    LICENSE_FILE_READ,
    LICENSE_FILE_VALUE,
    LICENSE_LFS_CLONE_LINE,
    LICENSE_LFS_LINE,
    LICENSE_LFS_POINTER,
    LICENSE_LFS_SHIPPED_LINE,
    LICENSE_NEAR_MISS,
    LICENSE_NEAR_MISS_BLOCKS_LINE,
    LICENSE_NEAR_MISS_BLOCKS_OPEN_LINE,
    LICENSE_NEAR_MISS_FIELD_LINE,
    LICENSE_NEAR_MISS_FIELD_OPEN_LINE,
    LICENSE_NEAR_MISS_LINE,
    LICENSE_NEAR_MISS_OPEN_LINE,
    LICENSE_NEAR_MISS_PACKAGE_LINE,
    LICENSE_TIE,
    LICENSE_TIE_BLOCKS_LINE,
    LICENSE_TIE_LINE,
)
from pitloom.messages._license_record_invalid import (
    LICENSE_RECORD_INVALID,
    LICENSE_RECORD_LINE,
)
from pitloom.messages._license_relationship_invalid import (
    LICENSE_RELATIONSHIP_ERROR_LINE,
    LICENSE_RELATIONSHIP_FROM_LINE,
    LICENSE_RELATIONSHIP_INVALID,
    LICENSE_RELATIONSHIP_TO_LINE,
)
from pitloom.messages._license_say import (
    say_license_db_missing,
    say_license_notice,
    say_license_several_texts,
    warn_license_db_unusable,
)

__all__ = [
    "AMBIGUOUS_FIELD_LINE",
    "AMBIGUOUS_LINE",
    "AMBIGUOUS_PASSED_LINE",
    "DATASET_FAMILY_LINE",
    "DB_MISSING_INFO_LINE",
    "DB_MISSING_LINE",
    "DB_UNUSABLE_LINE",
    "LICENSE_AMBIGUOUS",
    "LICENSE_CUSTOM_TEXT",
    "LICENSE_CUSTOM_TEXT_BLOCKS_LINE",
    "LICENSE_CUSTOM_TEXT_BLOCKS_OPEN_LINE",
    "LICENSE_CUSTOM_TEXT_CONCLUDED_LINE",
    "LICENSE_CUSTOM_TEXT_LINE",
    "LICENSE_DB_MISSING",
    "LICENSE_DB_UNUSABLE",
    "LICENSE_FAMILY",
    "LICENSE_FILE_AS_ANOTHER",
    "LICENSE_FILE_AS_STATED",
    "LICENSE_FILE_BESIDE_MODEL",
    "LICENSE_FILE_NAMES_LICENSES",
    "LICENSE_FILE_NAMES_LICENSES_OPEN",
    "LICENSE_FILE_NO_LICENSE",
    "LICENSE_FILE_NOT_TEXT",
    "LICENSE_FILE_PLACEHOLDER",
    "LICENSE_FILE_READ",
    "LICENSE_FILE_VALUE",
    "LICENSE_LFS_CLONE_LINE",
    "LICENSE_LFS_LINE",
    "LICENSE_LFS_POINTER",
    "LICENSE_LFS_SHIPPED_LINE",
    "LICENSE_NEAR_MISS",
    "LICENSE_NEAR_MISS_BLOCKS_LINE",
    "LICENSE_NEAR_MISS_BLOCKS_OPEN_LINE",
    "LICENSE_NEAR_MISS_FIELD_LINE",
    "LICENSE_NEAR_MISS_FIELD_OPEN_LINE",
    "LICENSE_NEAR_MISS_LINE",
    "LICENSE_NEAR_MISS_OPEN_LINE",
    "LICENSE_NEAR_MISS_PACKAGE_LINE",
    "LICENSE_NOTICE",
    "LICENSE_RECORD_INVALID",
    "LICENSE_RECORD_LINE",
    "LICENSE_RELATIONSHIP_ERROR_LINE",
    "LICENSE_RELATIONSHIP_FROM_LINE",
    "LICENSE_RELATIONSHIP_INVALID",
    "LICENSE_RELATIONSHIP_TO_LINE",
    "LICENSE_SEVERAL_TEXTS",
    "LICENSE_TIE",
    "LICENSE_TIE_BLOCKS_LINE",
    "LICENSE_TIE_LINE",
    "NOTICE_BLOCKS_LINE",
    "NOTICE_LINE",
    "PROJECT_FAMILY_LINE",
    "SEVERAL_TEXTS_BLOCKS_LINE",
    "SEVERAL_TEXTS_LINE",
    "say_dataset_family",
    "say_license_db_missing",
    "say_license_notice",
    "say_license_several_texts",
    "say_project_family",
    "warn_license_db_unusable",
]
