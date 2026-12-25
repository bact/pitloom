# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules of the slot of a licence candidate.

See also: :mod:`scripts.claim_schemas.records` (the conflict record).
"""

from __future__ import annotations

from typing import Final

from pitloom.core import claim as cm
from scripts.claim_schemas.parts import Rule, Schema, never, without

__all__ = ["LICENCE_SLOTS", "licence_slot_rules"]

#: The slots of a licence this version knows.
LICENCE_SLOTS: Final = (cm.LICENSE_DECLARED_SLOT, cm.LICENSE_CONCLUDED_SLOT)


def licence_slot_rules() -> list[Rule]:
    """R14: the slots a licence candidate does not fill, by its asserter
    and the kind of its source, asked of
    :func:`pitloom.core.claim.licence_slots`: those no kind gives the
    asserter, whatever the kind, then those one kind does not."""
    by_asserter: dict[tuple[str, ...], list[str]] = {}
    wrong: list[Schema] = []
    for asserter in cm.ASSERTERS:
        kinds: dict[tuple[str, ...], list[str]] = {}
        for kind in cm.SOURCE_KINDS:
            kinds.setdefault(cm.licence_slots(asserter, kind), []).append(kind)
        filled = [slot for slots in kinds for slot in slots]
        unfilled = tuple(without(LICENCE_SLOTS, filled))
        by_asserter.setdefault(unfilled, []).append(asserter)
        for slots, found in kinds.items():
            others = without(LICENCE_SLOTS, [*unfilled, *slots])
            if others:
                wrong.append(never(asserter=asserter, kind=found, slot=others))
    wrong += [
        never(asserter=who, slot=none) for none, who in by_asserter.items() if none
    ]
    return [Rule(("licence-slot-wrong",), schema) for schema in wrong]
