# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.assemble.spdx3._dep_version_conflict`: whether a
declared string and the lock's version of its package disagree, and which
gave way.

See also: test_deps_resolution_pins.py (the ``WARNING:`` lines of the same
choice), test_dep_version_record.py (the record made of it).
"""

from __future__ import annotations

import pytest

from pitloom.assemble.spdx3._dep_version_conflict import (
    VersionConflict,
    build_dependency_version_conflict,
)


@pytest.mark.parametrize(
    ("dep", "locked", "expected"),
    [
        # The lock gives way to a pin, and stands over a range.
        ("six==1.15.0", "1.16.0", VersionConflict("1.16.0")),
        ("idna>=4", "3.6", VersionConflict("3.6", ">=4")),
        # ``===`` compares the text; the string contradicts itself.
        ("idna===3.6.0", "3.6", VersionConflict("3.6")),
        ("idna==3.6,>=4", "3.6", VersionConflict("3.6")),
        # Unparseable, but for its pin.
        ("a b==1.0", "2.0", VersionConflict("2.0")),
        ("requests==1.0", "1.0.0", None),
        ("requests>=2.0", "2.31.0", None),
        ("requests", "2.31.0", None),
        ("not a valid == requirement >= string", "2.31.0", None),
        # ``===UNKNOWN`` is no claim, in any letter case (value-strength.md,
        # rule 2); the rest of the string is compared.
        ("six===UNKNOWN", "1.16.0", None),
        ("six===unknown", "1.16.0", None),
        ("six===UNKNOWN,>=1", "1.16.0", None),
        ("six===UNKNOWN,>=2", "1.16.0", VersionConflict("1.16.0", ">=2")),
    ],
    ids=[
        "pin",
        "range",
        "arbitrary-equality",
        "self-contradicting",
        "unparseable-pin",
        "pep440-equal",
        "range-met",
        "unpinned",
        "unparseable",
        "placeholder",
        "placeholder-lower-case",
        "placeholder-and-range-met",
        "placeholder-and-range",
    ],
)
def test_what_gave_way(dep: str, locked: str, expected: VersionConflict | None) -> None:
    assert build_dependency_version_conflict(dep, locked) == expected
