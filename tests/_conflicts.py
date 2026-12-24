# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a conflict is held as, in short: for the tests of its producers.

See also: :mod:`pitloom.core.field_conflict`.
"""

from __future__ import annotations

from pitloom.core import claim as cm
from pitloom.core.claim.conflict import conflict_statement, parse_conflict_statement
from pitloom.core.field_conflict import FieldConflict, record_of

__all__ = ["held_as"]


def held_as(conflict: FieldConflict) -> tuple[list[tuple[str, str]], str]:
    """The status and value of each candidate of the typed record of
    *conflict*, in order, and the rule of its one slot; the record breaks
    no rule and is read back from its statement as it is."""
    record = record_of(conflict)
    assert record is not None, conflict
    assert not cm.conflict_problems(record)
    read = parse_conflict_statement(conflict_statement(record)).usable_record
    assert read is not None
    assert len(read.candidates) == len(record.candidates)
    ((slot, rule),) = record.rules
    assert slot == record.field
    return [(c.status, str(c.claim.value)) for c in record.candidates], rule
