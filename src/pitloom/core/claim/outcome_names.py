# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The reasons of a model reader's limits and failures, the provisional
two of model provenance (weights not decoded, a format with no reader; no
writer yet) and the two outcomes no caller records, from the one
vocabulary (:mod:`pitloom.core.claim._vocab_outcome`), for a caller
outside :mod:`pitloom.core.claim` (the other outcomes are public there).

See also: :mod:`pitloom.core.claim` (the other outcomes and reasons) and
:mod:`pitloom.extract._source_outcomes` (the records that carry these).
"""

from __future__ import annotations

from pitloom.core.claim._vocab_outcome import (
    OUTCOME_UNAVAILABLE,
    OUTCOME_USED,
    REASON_FORMAT_UNSUPPORTED,
    REASON_OVER_READER_FIELD_LIMIT,
    REASON_OVER_READER_MODEL_LIMIT,
    REASON_READER_ABSENT,
    REASON_SOURCE_MALFORMED,
    REASON_WEIGHTS_UNDECODED,
)

__all__ = [
    "OUTCOME_UNAVAILABLE",
    "OUTCOME_USED",
    "REASON_FORMAT_UNSUPPORTED",
    "REASON_OVER_READER_FIELD_LIMIT",
    "REASON_OVER_READER_MODEL_LIMIT",
    "REASON_READER_ABSENT",
    "REASON_SOURCE_MALFORMED",
    "REASON_WEIGHTS_UNDECODED",
]
