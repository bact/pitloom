# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "Text and documents"
(``text`` in :data:`~pitloom.messages.TOPIC_TITLES`): their
entries, their lines and the helpers that say them.

See also: :mod:`pitloom.messages` (the mechanism),
:mod:`pitloom.messages.files` (the page split from this one) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._card_malformed import (
    CARD_BASE_ITEMS_LINE,
    CARD_BASE_SHAPE_LINE,
    CARD_ENCODING_LINE,
    CARD_LICENSE_ITEMS_LINE,
    CARD_LICENSE_NAME_LINE,
    CARD_LICENSE_SHAPE_LINE,
    CARD_LIMIT_LINE,
    CARD_LINE,
    CARD_MALFORMED,
    CARD_POINTER_LINE,
    CARD_RELATION_SHAPE_LINE,
    CARD_TAGS_SHAPE_LINE,
)
from pitloom.messages._json_malformed import (
    BOM_DROPPED_LINE,
    JSON_MALFORMED,
    JSON_MALFORMED_BOM,
    NOT_JSON_LINE,
    NOT_OBJECT_LINE,
    NOT_PARSED_LINE,
    json_failure,
)
from pitloom.messages._text_malformed import (
    TEXT_MALFORMED,
    TEXT_MALFORMED_NO_HEADERS,
    TEXT_MALFORMED_NOT_UTF8,
    TEXT_MALFORMED_RECORD,
    TEXT_MALFORMED_REGISTRY,
)
from pitloom.messages._text_malformed_warning import (
    registry_name_error,
    warn_element_surrogates,
    warn_identity_replaced,
    warn_license_surrogates,
    warn_lone_surrogates,
    warn_metadata_no_headers,
    warn_metadata_not_utf8,
    warn_record_partial,
    warn_registry_file_name,
    warn_registry_name_skipped,
    warn_run_surrogates,
    warn_same_spelling,
)
from pitloom.messages._text_unsafe import (
    DATASET_TEXT_LINE,
    MERGED_TEXT_LINE,
    MODEL_TEXT_LINE,
    TEXT_UNSAFE,
)
from pitloom.messages._text_unsafe_say import warn_text_unsafe

__all__ = [
    "BOM_DROPPED_LINE",
    "CARD_BASE_ITEMS_LINE",
    "CARD_BASE_SHAPE_LINE",
    "CARD_LICENSE_ITEMS_LINE",
    "CARD_LICENSE_NAME_LINE",
    "CARD_LICENSE_SHAPE_LINE",
    "CARD_ENCODING_LINE",
    "CARD_LIMIT_LINE",
    "CARD_POINTER_LINE",
    "CARD_LINE",
    "CARD_MALFORMED",
    "CARD_RELATION_SHAPE_LINE",
    "CARD_TAGS_SHAPE_LINE",
    "DATASET_TEXT_LINE",
    "MERGED_TEXT_LINE",
    "JSON_MALFORMED",
    "JSON_MALFORMED_BOM",
    "MODEL_TEXT_LINE",
    "NOT_JSON_LINE",
    "NOT_OBJECT_LINE",
    "NOT_PARSED_LINE",
    "TEXT_MALFORMED",
    "TEXT_MALFORMED_NOT_UTF8",
    "TEXT_MALFORMED_NO_HEADERS",
    "TEXT_MALFORMED_RECORD",
    "TEXT_MALFORMED_REGISTRY",
    "TEXT_UNSAFE",
    "json_failure",
    "registry_name_error",
    "warn_element_surrogates",
    "warn_identity_replaced",
    "warn_license_surrogates",
    "warn_lone_surrogates",
    "warn_metadata_no_headers",
    "warn_metadata_not_utf8",
    "warn_record_partial",
    "warn_registry_file_name",
    "warn_registry_name_skipped",
    "warn_run_surrogates",
    "warn_same_spelling",
    "warn_text_unsafe",
]
