# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Leave out of a claim Pitloom did not write (a library caller's, a
fragment's) each entry of ``agrees`` that breaks a rule, and say so: the
rest of the claim, and of the record that holds it, stays.

See also: :func:`pitloom.core.claim.agrees.sound_agrees` (which entries).
"""

from __future__ import annotations

import logging
from dataclasses import replace

from pitloom.core import claim as cm
from pitloom.core.claim.agrees import sound_agrees
from pitloom.messages import emit
from pitloom.messages.claims import CLAIM_INVALID_AGREEING_SOURCE

__all__ = ["kept_agrees", "kept_record"]

log = logging.getLogger(__name__)


def kept_agrees(claim: cm.Claim, file: str | None = None) -> cm.Claim:
    """*claim*, its sound entries of ``agrees`` alone, with a ``WARNING:``
    naming *file* (``None``: the claim's source) when one is left out. It is
    said once for each file, field and set of rules broken, not for each
    entry: two entries that break the same rules give one line."""
    sound, broken = sound_agrees(claim)
    if broken:
        named = file or (claim.source.label if claim.source else "") or "-"
        rules = ", ".join(sorted({found.code for found in broken}))
        emit(
            log,
            CLAIM_INVALID_AGREEING_SOURCE,
            logging.WARNING,
            once=f"agrees-left-out|{named}|{claim.field}|{rules}",
            file=named,
            claim_field=claim.field or "-",
            broken_rules=rules,
        )
    return sound


def kept_record(record: cm.ConflictRecord) -> cm.ConflictRecord:
    """*record*, the claim of each candidate through :func:`kept_agrees`,
    naming the candidate's fragment when it has one."""
    return replace(
        record,
        candidates=tuple(
            replace(one, claim=kept_agrees(one.claim, one.fragment))
            for one in record.candidates
        ),
    )
