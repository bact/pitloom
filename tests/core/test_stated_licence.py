# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.stated_licence`, and the merge of two
metadata that keeps both sides' stated licences.

See also: tests/extract/project/test_stated_licences.py (the readers).
"""

from __future__ import annotations

import pytest

from pitloom.core.claim import SourceRef
from pitloom.core.project import ProjectMetadata, merge_project_metadata
from pitloom.core.stated_licence import (
    StatedLicence,
    joined_licences,
    stated_licences,
)

_A, _B = SourceRef(label="a"), SourceRef(label="b")
_POINTER = (
    f"version https://git-lfs.github.com/spec/v1\noid sha256:{'0' * 64}\nsize 12\n"
)


@pytest.mark.parametrize("text", [None, "", " \n", _POINTER, ()])
def test_a_source_that_states_nothing_is_left_out(
    text: str | tuple[str, ...] | None,
) -> None:
    assert stated_licences((text, _A), ("UNKNOWN", _B)) == (
        StatedLicence("UNKNOWN", _B),
    )


def test_a_value_is_kept_as_written() -> None:
    for text in (" mit\n", ("License :: b", "License :: a")):
        assert stated_licences((text, _A)) == (StatedLicence(text, _A),)


def test_joined_licences_keep_their_order_each_once() -> None:
    one, two = StatedLicence("MIT", _A), StatedLicence("MIT", _B)
    assert joined_licences((two, one), (one, two, two)) == (two, one)


@pytest.mark.parametrize(
    ("primary", "secondary", "kept"),
    [
        ("MIT", "ISC", "MIT"),
        ("UNKNOWN", "ISC", "ISC"),
        (None, "ISC", "ISC"),
        ("MIT", None, "MIT"),
    ],
    ids=["both", "placeholder", "gap", "one"],
)
def test_a_merge_keeps_what_both_sides_state(
    primary: str | None, secondary: str | None, kept: str
) -> None:
    """Whichever side's licence stands."""

    def side(value: str | None, source: SourceRef) -> ProjectMetadata:
        found = ProjectMetadata(name="demo", license_name=value)
        found.stated_licences = stated_licences((value, source))
        if value:
            found.provenance["license"] = f"Source: {source.label}"
        return found

    merged = merge_project_metadata(side(primary, _A), side(secondary, _B))
    assert merged.license_name == kept
    assert merged.stated_licences == stated_licences((primary, _A), (secondary, _B))
