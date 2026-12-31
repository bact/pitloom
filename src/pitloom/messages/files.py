# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "Files and size caps"
(``files`` in :data:`~pitloom.messages.TOPIC_TITLES`): their
entries, their lines and the helpers that say them.

See also: :mod:`pitloom.messages.file_discovery` (a directory that cannot be
listed), :mod:`pitloom.messages` (the mechanism),
:mod:`pitloom.messages.text` (the page split from this one) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._field_tables import (
    AGAIN_EMBED,
    AGAIN_IMPORT,
    AGAIN_MERGE,
    AGAIN_VALIDATE,
    CONFIG_USE,
    DISCOVERY_USE,
    INPUT_USE,
    LICENSE_USE,
    METADATA_USE,
    REGISTRY_USE,
    SBOM_USE,
)
from pitloom.messages._file_unreadable import (
    DIR_READ_LINE,
    FILE_UNREADABLE,
    FILE_UNREADABLE_LINKED_HUB_REPO,
    FILE_UNREADABLE_NOT_DECLARED_ENCODING,
    FILE_UNREADABLE_NOT_UTF8,
    FILE_UNREADABLE_OUTSIDE,
    FILE_UNREADABLE_OUTSIDE_MODEL,
    FILE_UNREADABLE_OUTSIDE_REPOSITORY,
    LINKED_HUB_ERROR_LINE,
    OUTSIDE_MODEL_ERROR_LINE,
    OUTSIDE_MODEL_LINE,
    OUTSIDE_REPOSITORY_COUNT_LINE,
    OUTSIDE_REPOSITORY_LINE,
    OUTSIDE_SCANNED_ERROR_LINE,
    OUTSIDE_SCANNED_LINE,
    PAYLOAD_OUTSIDE_COUNT_LINE,
    PAYLOAD_OUTSIDE_LINE,
)
from pitloom.messages._file_unreadable_warning import (
    current_dir_error,
    dir_unlistable_error,
    dir_unlistable_os_error,
    file_unreadable_error,
    file_unreadable_os_error,
    file_unwritable_error,
    sbom_not_utf8_error,
    sbom_not_utf8_text,
    system_failure,
    warn_file_unreadable,
    warn_payload_unreadable,
)
from pitloom.messages._over_cap import (
    CLONE_LINE,
    COMPANION_NOT_READ,
    DOWNLOAD_LINE,
    GIT_OUTPUT_LINE,
    METADATA_NOT_READ,
    OVER_CAP,
    OVER_CAP_DATASET_HASH_SIZE,
    OVER_CAP_MODEL_EXTRACT_SIZE,
    OVER_CAP_READER_FIELD_LIMIT,
    OVER_CAP_READER_MODEL_LIMIT,
    OVER_CAP_SIZE_NUMBER_LIMIT,
    SOURCE_LINE,
    Cap,
)
from pitloom.messages._over_cap_warning import (
    over_cap_of,
    reached_cap,
    reached_cap_of,
    warn_archive_member_over_cap,
    warn_metadata_budget,
    warn_over_cap,
    warn_over_comparison,
)

__all__ = [
    "CLONE_LINE",
    "COMPANION_NOT_READ",
    "Cap",
    "DIR_READ_LINE",
    "DISCOVERY_USE",
    "DOWNLOAD_LINE",
    "FILE_UNREADABLE",
    "FILE_UNREADABLE_LINKED_HUB_REPO",
    "FILE_UNREADABLE_NOT_DECLARED_ENCODING",
    "FILE_UNREADABLE_NOT_UTF8",
    "FILE_UNREADABLE_OUTSIDE",
    "FILE_UNREADABLE_OUTSIDE_MODEL",
    "FILE_UNREADABLE_OUTSIDE_REPOSITORY",
    "GIT_OUTPUT_LINE",
    "LINKED_HUB_ERROR_LINE",
    "METADATA_NOT_READ",
    "OUTSIDE_MODEL_ERROR_LINE",
    "OUTSIDE_MODEL_LINE",
    "OUTSIDE_SCANNED_ERROR_LINE",
    "OUTSIDE_SCANNED_LINE",
    "OUTSIDE_REPOSITORY_COUNT_LINE",
    "OUTSIDE_REPOSITORY_LINE",
    "PAYLOAD_OUTSIDE_COUNT_LINE",
    "PAYLOAD_OUTSIDE_LINE",
    "OVER_CAP",
    "OVER_CAP_DATASET_HASH_SIZE",
    "OVER_CAP_MODEL_EXTRACT_SIZE",
    "OVER_CAP_READER_FIELD_LIMIT",
    "OVER_CAP_READER_MODEL_LIMIT",
    "OVER_CAP_SIZE_NUMBER_LIMIT",
    "CONFIG_USE",
    "INPUT_USE",
    "LICENSE_USE",
    "METADATA_USE",
    "REGISTRY_USE",
    "AGAIN_EMBED",
    "AGAIN_IMPORT",
    "AGAIN_MERGE",
    "AGAIN_VALIDATE",
    "SBOM_USE",
    "sbom_not_utf8_error",
    "sbom_not_utf8_text",
    "SOURCE_LINE",
    "current_dir_error",
    "dir_unlistable_error",
    "dir_unlistable_os_error",
    "file_unreadable_error",
    "file_unreadable_os_error",
    "file_unwritable_error",
    "over_cap_of",
    "reached_cap",
    "reached_cap_of",
    "system_failure",
    "warn_archive_member_over_cap",
    "warn_metadata_budget",
    "warn_over_comparison",
    "warn_payload_unreadable",
    "warn_file_unreadable",
    "warn_over_cap",
]
