# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The JSON statement of a conflict record, for a caller outside the
package: its writer, its reader, the order of its candidates and its key
sets.

See also: :mod:`pitloom.core.claim._conflict_json` (the code) and
:mod:`pitloom.core.claim` (the records and the vocabularies).
"""

from __future__ import annotations

from pitloom.core.claim._conflict_json import (
    CANDIDATE_CLAIM_KEYS,
    CANDIDATE_OWN_KEYS,
    CONFLICT_STATEMENT_KEYS,
    ParsedConflict,
    conflict_statement,
    ordered_conflict,
    parse_conflict_statement,
)

__all__ = [
    "CANDIDATE_CLAIM_KEYS",
    "CANDIDATE_OWN_KEYS",
    "CONFLICT_STATEMENT_KEYS",
    "ParsedConflict",
    "conflict_statement",
    "ordered_conflict",
    "parse_conflict_statement",
]
