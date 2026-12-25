# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The entry of a licence that stands for a list
(:mod:`pitloom.extract._license_root_list`).

See also: tests/assemble/test_license_one_source.py and
tests/assemble/test_license_two_sources.py (which licences stand).
"""

from __future__ import annotations

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.field_conflict import (
    ConflictSide,
    UntypedConflict,
    source_order_conflict,
)
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_entries import LicenceOrigin, stated_licence_entry
from pitloom.extract._license_root import read_root_licences
from pitloom.extract._license_root_list import noted
from pitloom.extract._license_root_read import RootLicence

_LEFT_OUT = "classifiers left out: ISC License (ISCL), Zlib"
_STATED = stated_licence_entry(
    LicenceOrigin(cm.SourceRef(label="PKG-INFO", kind=cm.KIND_CORE_METADATA))
)


def test_the_classifiers_left_out_are_noted() -> None:
    licence = noted(RootLicence("MIT", _STATED), ["ISC License (ISCL)", "Zlib"])
    assert (licence.value, licence.entry) == ("MIT", f"{_STATED} | Note: {_LEFT_OUT}")
    assert isinstance(licence.entry, LegacyEntry)
    assert licence.entry.claim.note == _LEFT_OUT


def test_the_words_of_a_caller_are_kept_as_given() -> None:
    licence = noted(RootLicence("MIT", "Source: PKG-INFO"), ["Zlib"])
    assert licence.entry == "Source: PKG-INFO"


@pytest.mark.parametrize(
    "conflict",
    [
        UntypedConflict(
            (
                {"value": "MIT", "role": "declared"},
                {"value": "ISC", "role": "declared", "source": "my words"},
                {"value": " ", "role": "declared"},
            )
        ),
        source_order_conflict(
            "license", ConflictSide("MIT", ""), ConflictSide("ISC", "my words")
        ),
    ],
    ids=["three", "two"],
)
def test_a_conflict_a_library_caller_recorded_is_in_the_record(
    conflict: UntypedConflict,
) -> None:
    """With the caller's words as the note; a value of white space is none,
    and a statement of a project file is no side."""
    metadata = ProjectMetadata(name="demo", version="1", license_name="MIT")
    metadata.field_conflicts["license"] = (conflict,)
    file = cm.SourceRef(label="LICENSE", kind=cm.KIND_PACKAGE_FILE)
    metadata.stated_licences = (StatedLicence("MIT", file, is_file=True),)
    found = read_root_licences(metadata)
    assert found.record is not None and found.concluded is None
    assert [
        (c.claim.value, c.status, c.claim.asserter, c.claim.note)
        for c in found.record.candidates
    ] == [
        ("MIT", cm.COEXISTING, cm.SBOM_AUTHOR, None),
        ("ISC", cm.PASSED_OVER, cm.SBOM_AUTHOR, "my words"),
    ]
