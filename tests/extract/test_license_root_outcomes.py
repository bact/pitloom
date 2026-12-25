# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One source, one outcome: a file read stands before the refusal of it.

See also: tests/assemble/test_licence_source_outcomes.py (the outcomes in an
SBOM).
"""

from __future__ import annotations

from pitloom.core import claim as cm
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_outcomes import OUTSIDE, tried_files
from pitloom.extract._license_root_files import NOTHING_HELD
from pitloom.extract._license_root_outcomes import licence_outcomes
from pitloom.extract._license_root_read import read_alone


def test_a_file_read_by_one_reader_and_refused_by_another() -> None:
    def read(label: str, text: str) -> StatedLicence:
        source = cm.SourceRef(label=label, kind=cm.KIND_PACKAGE_FILE)
        return StatedLicence(text, source, is_file=True)

    stated = [read("A", "MIT"), read("B", "UNKNOWN")]
    files = [one for s in stated if (one := read_alone(s, beside_stated=False))]
    assert len(files) == 2
    tried = tried_files(["A", "B", "C"], dict.fromkeys("ABC", OUTSIDE))
    found = licence_outcomes((), files, NOTHING_HELD, tried)
    # A is a claim, so it has none
    assert [(one.source.label, one.outcome) for one in found] == [
        ("B", cm.OUTCOME_INCONCLUSIVE),
        ("C", cm.OUTCOME_REFUSED),
    ]
