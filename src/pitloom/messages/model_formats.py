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

from pitloom.messages._model_stub import (
    NO_READER,
    NO_READER_DIRECTORY_LINE,
    NO_READER_FILE_LINE,
)
from pitloom.messages._serialisation_ambiguous import (
    CONTAINER_BESIDE_SELF_DESCRIBING_LINE,
    CONTAINER_IN_PACKAGE_LINE,
    CONTAINER_NOT_GROUPED_LINE,
    CONTAINER_PRIMARY_NO_ENTRY_LINE,
    SERIALISATION_AMBIGUOUS,
    SERIALISATION_AMBIGUOUS_MARKER,
    SERIALISATION_NOT_LISTED_LINE,
    SERIALISATIONS_LISTED_LINE,
    SERIALISATIONS_NAMED_LINE,
)
from pitloom.messages._weight_reader import (
    WEIGHT_READER_MISSING,
    WEIGHT_READER_MISSING_COMPRESSED_LINE,
    WEIGHT_READER_MISSING_LINE,
)

__all__ = [
    "CONTAINER_BESIDE_SELF_DESCRIBING_LINE",
    "CONTAINER_IN_PACKAGE_LINE",
    "CONTAINER_NOT_GROUPED_LINE",
    "CONTAINER_PRIMARY_NO_ENTRY_LINE",
    "NO_READER",
    "NO_READER_DIRECTORY_LINE",
    "NO_READER_FILE_LINE",
    "SERIALISATIONS_LISTED_LINE",
    "SERIALISATIONS_NAMED_LINE",
    "SERIALISATION_AMBIGUOUS",
    "SERIALISATION_AMBIGUOUS_MARKER",
    "SERIALISATION_NOT_LISTED_LINE",
    "WEIGHT_READER_MISSING",
    "WEIGHT_READER_MISSING_COMPRESSED_LINE",
    "WEIGHT_READER_MISSING_LINE",
]
