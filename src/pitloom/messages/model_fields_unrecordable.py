# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "Model fields not
recordable" (``model-fields-unrecordable`` in
:data:`~pitloom.messages.TOPIC_TITLES`): their entries and their lines.

See also: :mod:`pitloom.messages.model_fields` (the other model fields)
and :mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._model_field import FIELD_NOT_RECORDABLE
from pitloom.messages._model_field_fragment import (
    BASE_FACTS_NOT_RECORDED_LINE,
    FIELD_NOT_RECORDABLE_FRAGMENT,
    FIELD_NOT_RECORDABLE_FRAGMENT_BASE,
    FIELD_NOT_RECORDABLE_MERGE,
    FRAGMENT_BASE_LINK_LINES,
    FRAGMENT_BASE_NAME_LINES,
    FRAGMENT_BASE_RENAME_LINES,
    FRAGMENT_DATASET_FILL_LINES,
    LINEAGE_NOT_RECORDED_LINE,
)

__all__ = [
    "BASE_FACTS_NOT_RECORDED_LINE",
    "FIELD_NOT_RECORDABLE",
    "FIELD_NOT_RECORDABLE_FRAGMENT",
    "FIELD_NOT_RECORDABLE_FRAGMENT_BASE",
    "FIELD_NOT_RECORDABLE_MERGE",
    "FRAGMENT_BASE_LINK_LINES",
    "FRAGMENT_BASE_NAME_LINES",
    "FRAGMENT_BASE_RENAME_LINES",
    "FRAGMENT_DATASET_FILL_LINES",
    "LINEAGE_NOT_RECORDED_LINE",
]
