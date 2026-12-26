# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A candidate of a conflict record as written: its JSON object and the
one text of it.

:func:`candidate_record` is what the statement holds for a candidate;
:func:`candidate_text` is the identity of a candidate as written, by
which the checks tell a repeated candidate and the order breaks a tie.
Two candidates that differ only in a display control and its own six
characters of escape (``\\u202e``) are written alike: they are one
candidate to a reader of the statement. A ``|`` is kept, so ``a|b.py``
and ``a/b.py`` are two.

See also: :mod:`pitloom.core.claim._conflict_json` (the statement),
:mod:`pitloom.core.claim._check_conflict` (the rules of a record).
"""

from __future__ import annotations

import json
from dataclasses import fields
from typing import TYPE_CHECKING, Final

from pitloom.core.claim._records import Candidate
from pitloom.core.claim._string import claim_record
from pitloom.core.provenance import provenance_json_text

if TYPE_CHECKING:
    from pitloom.core.claim._string import ClaimRecord

__all__ = ["CANDIDATE_OWN_KEYS", "candidate_record", "candidate_text"]

#: The keys of a candidate that a claim record has not: the fields of
#: :class:`~pitloom.core.claim._records.Candidate` beside its claim, as
#: named.
CANDIDATE_OWN_KEYS: Final[frozenset[str]] = frozenset(
    field.name for field in fields(Candidate) if field.name != "claim"
)


def candidate_record(candidate: Candidate) -> ClaimRecord:
    """*candidate* as an object, its keys in the order of RFC 8785: the
    record of its claim (:func:`~pitloom.core.claim._string.claim_record`)
    and its own keys, sanitised alike; ``None`` writes no key."""
    found = claim_record(candidate.claim)
    for key in CANDIDATE_OWN_KEYS:
        value: str | None = getattr(candidate, key)
        if value is not None:
            found[key] = provenance_json_text(value)
    return dict(sorted(found.items(), key=lambda item: item[0].encode("utf-16-be")))


def candidate_text(candidate: Candidate) -> str:
    """*candidate* as written, as one text: equal for two candidates a
    reader of the statement cannot tell apart."""
    return json.dumps(candidate_record(candidate))
