# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The reasons of a model reader's limits and failures, the two of
model provenance (weights not decoded, no writer yet; a format with no
reader), the five of a tool run (held to a local cache; one that did not
finish; one that does not apply; a report of no weight signals; no
reference to compare with), the two of a licence file not read (past a
limit, outside its project), and the two outcomes no caller records, from
the one vocabulary (:mod:`pitloom.core.claim._vocab_outcome`), for a
caller outside :mod:`pitloom.core.claim` (the other outcomes are public
there).

See also: :mod:`pitloom.core.claim` (the other outcomes and reasons) and
:mod:`pitloom.extract._source_outcomes` (the records that carry these).
"""

from __future__ import annotations

from pitloom.core.claim._vocab_outcome import (
    NO_CLAIM_NO_REFERENCE,
    NO_CLAIM_NO_WEIGHT_SIGNALS,
    OUTCOME_UNAVAILABLE,
    OUTCOME_USED,
    REASON_FORMAT_UNSUPPORTED,
    REASON_NO_READER,
    REASON_NOT_CACHED,
    REASON_OUTSIDE_PROJECT,
    REASON_OVER_LICENSE_FILE_LIMIT,
    REASON_OVER_READER_FIELD_LIMIT,
    REASON_OVER_READER_MODEL_LIMIT,
    REASON_SOURCE_MALFORMED,
    REASON_TOOL_FAILED,
    REASON_TOOL_NOT_APPLICABLE,
    REASON_WEIGHTS_UNDECODED,
)

__all__ = [
    "NO_CLAIM_NO_REFERENCE",
    "NO_CLAIM_NO_WEIGHT_SIGNALS",
    "OUTCOME_UNAVAILABLE",
    "OUTCOME_USED",
    "REASON_FORMAT_UNSUPPORTED",
    "REASON_NO_READER",
    "REASON_NOT_CACHED",
    "REASON_OUTSIDE_PROJECT",
    "REASON_OVER_LICENSE_FILE_LIMIT",
    "REASON_OVER_READER_FIELD_LIMIT",
    "REASON_OVER_READER_MODEL_LIMIT",
    "REASON_SOURCE_MALFORMED",
    "REASON_TOOL_FAILED",
    "REASON_TOOL_NOT_APPLICABLE",
    "REASON_WEIGHTS_UNDECODED",
]
