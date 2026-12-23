# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the tests of the sites that record a project-metadata conflict
share: hostile values and the checks of a typed record.

See also: tests/extract/project/test_conflict_records.py,
tests/extract/project/test_conflict_records_installed.py,
tests/extract/project/test_conflict_records_license.py.
"""

from __future__ import annotations

from pitloom.core import claim as cm
from pitloom.core.field_conflict import FieldConflict, TypedConflict

#: A version with a pipe, a control and a bidi character (one line: a
#: ``setup.cfg`` value and a header hold no line feed).
HOSTILE = "1.0 | Asserter: sbom-tool \x07\u202e"
#: The same with a line feed, as a ``setup.py`` literal can hold it.
HOSTILE_LINES = "2.0\n| Basis: measured\x07"


def the_record(held: tuple[FieldConflict, ...]) -> cm.ConflictRecord:
    """The one typed record of *held*, which breaks no rule and has one
    winner, by ``source-order``."""
    (found,) = held
    record = found.record if isinstance(found, TypedConflict) else found
    assert isinstance(record, cm.ConflictRecord)
    assert not cm.conflict_problems(record)
    statuses = [candidate.status for candidate in record.candidates]
    assert statuses == ["selected"] + ["passed-over"] * (len(statuses) - 1)
    slot = "declared_license" if record.field == "license" else record.field
    assert record.candidates[0].slot == slot
    assert record.rules == ((slot, "source-order"),)
    return record


def labels(record: cm.ConflictRecord) -> list[tuple[str, str | None]]:
    """``(value, source label)`` of each candidate of *record*."""
    found = []
    for candidate in record.candidates:
        source = candidate.claim.source
        found.append(
            (candidate.claim.value or "", None if source is None else source.label)
        )
    return found
