# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The JSON statement of a conflict record, for a caller outside the
package: its writer, its reader, the order of its candidates, the one text
of a candidate as written, its key sets and the fields that hold a list.

See also: :mod:`pitloom.core.claim._conflict_json` (the code),
:mod:`pitloom.core.claim._candidate_json` (a candidate),
:mod:`pitloom.core.claim._check_conflict` (the checks) and
:mod:`pitloom.core.claim` (the records and the vocabularies).
"""

from __future__ import annotations

from pitloom.core.claim._candidate_json import candidate_text
from pitloom.core.claim._check_conflict import LIST_FIELDS
from pitloom.core.claim._conflict_json import (
    CANDIDATE_OWN_KEYS,
    CONFLICT_STATEMENT_KEYS,
    ParsedConflict,
    conflict_statement,
    ordered_conflict,
    parse_conflict_statement,
    record_escaped,
)

__all__ = [
    "CANDIDATE_OWN_KEYS",
    "CONFLICT_STATEMENT_KEYS",
    "LIST_FIELDS",
    "ParsedConflict",
    "candidate_text",
    "conflict_statement",
    "ordered_conflict",
    "parse_conflict_statement",
    "record_escaped",
]
