# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "Model formats not read"
(``model-formats`` in :data:`~pitloom.messages.TOPIC_TITLES`): their
entries, their lines and the helpers that say them.

See also: :mod:`pitloom.messages` (the mechanism),
:mod:`pitloom.messages.models` (the other AI model families) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._no_reader import (
    NO_READER,
    NO_READER_DIRECTORY_LINE,
    NO_READER_DIRECTORY_NOT_ON_DISK_LINE,
    NO_READER_DIRECTORY_UNLISTED_LINE,
    NO_READER_FILE_LINE,
    NO_READER_FILE_UNLISTED_LINE,
)
from pitloom.messages._serialisation_ambiguous import (
    CONTAINER_BESIDE_SELF_DESCRIBING_LINE,
    CONTAINER_IN_PACKAGE_LINE,
    CONTAINER_NOT_GROUPED_LINE,
    CONTAINER_PRIMARY_NO_ENTRY_LINE,
    NAMED_IN_DIRECTORY_LINE,
    SERIALISATION_AMBIGUOUS,
    SERIALISATION_AMBIGUOUS_IN_DIRECTORY,
    SERIALISATION_AMBIGUOUS_MARKER,
    SERIALISATION_AMBIGUOUS_NESTED,
    SERIALISATIONS_LISTED_LINE,
    SERIALISATIONS_NAMED_LINE,
)

__all__ = [
    "CONTAINER_BESIDE_SELF_DESCRIBING_LINE",
    "CONTAINER_IN_PACKAGE_LINE",
    "CONTAINER_NOT_GROUPED_LINE",
    "CONTAINER_PRIMARY_NO_ENTRY_LINE",
    "NO_READER",
    "NO_READER_DIRECTORY_LINE",
    "NO_READER_DIRECTORY_NOT_ON_DISK_LINE",
    "NO_READER_DIRECTORY_UNLISTED_LINE",
    "NO_READER_FILE_LINE",
    "NO_READER_FILE_UNLISTED_LINE",
    "SERIALISATIONS_LISTED_LINE",
    "NAMED_IN_DIRECTORY_LINE",
    "SERIALISATIONS_NAMED_LINE",
    "SERIALISATION_AMBIGUOUS",
    "SERIALISATION_AMBIGUOUS_MARKER",
    "SERIALISATION_AMBIGUOUS_IN_DIRECTORY",
    "SERIALISATION_AMBIGUOUS_NESTED",
]
