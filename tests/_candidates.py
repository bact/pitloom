# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A candidate of a conflict record made from flat keywords, as the
statement writes it: each is the candidate's own or its claim's.

See also: :class:`pitloom.core.claim.Candidate`,
:data:`pitloom.core.claim.conflict.CANDIDATE_OWN_KEYS`.
"""

from __future__ import annotations

import dataclasses
from typing import Any

from pitloom.core.claim import Candidate, Claim
from pitloom.core.claim.conflict import CANDIDATE_OWN_KEYS


def changed(before: Candidate, **changes: Any) -> Candidate:
    """*before* with *changes* made to it, or to its claim."""
    own = {key: changes.pop(key) for key in CANDIDATE_OWN_KEYS & changes.keys()}
    claim = dataclasses.replace(before.claim, **changes)
    return dataclasses.replace(before, claim=claim, **own)


def candidate(field: str, status: Any, **facets: Any) -> Candidate:
    """The candidate of a record of *field* with *status* and *facets*."""
    return changed(Candidate(claim=Claim(field=field), status=status), **facets)
