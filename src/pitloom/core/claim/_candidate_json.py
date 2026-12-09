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
from typing import Final

from pitloom.core.claim._records import Candidate, Claim
from pitloom.core.claim._string import claim_record
from pitloom.core.provenance import provenance_json_text

__all__ = ["CANDIDATE_OWN_KEYS", "candidate_record", "candidate_text"]

#: The keys of a candidate that a claim record has not: ``fragment``, the
#: fragment file a candidate of a merge-made record came from.
CANDIDATE_OWN_KEYS: Final[frozenset[str]] = frozenset(
    {"status", "slot", "ref", "value_type", "fragment"}
)


def candidate_record(
    field: str, candidate: Candidate
) -> dict[str, str | list[str] | list[dict[str, str]]]:
    """*candidate* of a record for *field* as an object, its keys in the
    order of RFC 8785: its facets as the claim record of the claim it is
    (:func:`~pitloom.core.claim._string.claim_record`), then its own keys,
    sanitised alike; ``None`` writes no key."""
    claim = Claim(
        field=field,
        source=candidate.source,
        asserter=candidate.asserter,
        method=candidate.method,
        technique=candidate.technique,
        tool=candidate.tool,
        basis=candidate.basis,
        reason=candidate.reason,
        rule=candidate.rule,
        value=candidate.value,
        note=candidate.note,
    )
    found = claim_record(claim)
    own = {
        "status": candidate.status,
        "slot": candidate.slot,
        "ref": candidate.ref,
        "value_type": candidate.value_type,
        "fragment": candidate.fragment,
    }
    for key, value in own.items():
        if value is not None:
            found[key] = provenance_json_text(value)
    return dict(sorted(found.items(), key=lambda item: item[0].encode("utf-16-be")))


def candidate_text(field: str, candidate: Candidate) -> str:
    """*candidate* as written, as one text: equal for two candidates a
    reader of the statement cannot tell apart."""
    return json.dumps(candidate_record(field, candidate))
