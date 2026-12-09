# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The outcome ``partial`` and the reasons of a model reader's limits and
failures, from the one vocabulary (:mod:`pitloom.core.claim._vocab`), for
a caller outside :mod:`pitloom.core.claim`.

See also: :mod:`pitloom.core.claim` (the other outcomes and reasons) and
:mod:`pitloom.extract._source_outcomes` (the records that carry these).
"""

from __future__ import annotations

from pitloom.core.claim._vocab import (
    OUTCOME_PARTIAL,
    REASON_FORMAT_UNSUPPORTED,
    REASON_OVER_READER_FIELD_LIMIT,
    REASON_OVER_READER_MODEL_LIMIT,
    REASON_SOURCE_MALFORMED,
)

__all__ = [
    "OUTCOME_PARTIAL",
    "REASON_FORMAT_UNSUPPORTED",
    "REASON_OVER_READER_FIELD_LIMIT",
    "REASON_OVER_READER_MODEL_LIMIT",
    "REASON_SOURCE_MALFORMED",
]
