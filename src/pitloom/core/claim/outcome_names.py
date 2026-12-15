# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The reasons of a model reader's limits and failures, and the
provisional one of weights not read (no writer yet), from the one
vocabulary (:mod:`pitloom.core.claim._vocab`), for a caller outside
:mod:`pitloom.core.claim` (the outcome ``partial`` is public there).

See also: :mod:`pitloom.core.claim` (the other outcomes and reasons) and
:mod:`pitloom.extract._source_outcomes` (the records that carry these).
"""

from __future__ import annotations

from pitloom.core.claim._vocab import (
    REASON_FORMAT_UNSUPPORTED,
    REASON_OVER_READER_FIELD_LIMIT,
    REASON_OVER_READER_MODEL_LIMIT,
    REASON_SOURCE_MALFORMED,
    REASON_WEIGHTS_UNREAD,
)

__all__ = [
    "REASON_FORMAT_UNSUPPORTED",
    "REASON_OVER_READER_FIELD_LIMIT",
    "REASON_OVER_READER_MODEL_LIMIT",
    "REASON_SOURCE_MALFORMED",
    "REASON_WEIGHTS_UNREAD",
]
