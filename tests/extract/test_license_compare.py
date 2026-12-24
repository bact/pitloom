# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two licence fields that LicenseID cannot read, compared
(:mod:`pitloom.extract._license_compare`).

See also: tests/assemble/test_license_two_sources.py (the answers for two
sources).
"""

from __future__ import annotations

import pytest

from pitloom.core import claim as cm
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_compare import (
    SourceLicences,
    differing,
    differing_within,
    source_licences,
)


def _source(text: str) -> SourceLicences:
    ref = cm.SourceRef(label="PKG-INFO", kind=cm.KIND_CORE_METADATA)
    return source_licences([StatedLicence(text, ref)])


@pytest.mark.parametrize(
    ("first", "second", "apart"),
    [
        ("MIT or BSD", "mit OR BSD", False),
        ("MIT or BSD", "((MIT OR BSD))", False),
        ("MIT or BSD", "BSD or MIT or GPL", True),
        ("MIT AND (BSD OR GPL)", "(MIT AND BSD) OR GPL", True),
        ("MIT or", "MIT or BSD", True),
        ("(MIT or BSD) AND (GPL or Zlib)", "MIT or BSD) AND (GPL or Zlib", True),
    ],
)
def test_two_expressions_that_cannot_be_read(
    first: str, second: str, apart: bool
) -> None:
    ours, theirs = _source(first), _source(second)
    assert all(source.fields[0].is_broken for source in (ours, theirs))
    for pair in ((ours, theirs), (theirs, ours)):
        assert (differing(*pair) is not None) is apart


@pytest.mark.parametrize(
    ("first", "second", "apart"),
    [
        ("MIT", "MIT OR Zlib", True),
        ("MIT OR", "MIT", True),
        ("MIT or BSD", "MIT", True),
        ("BSD License", "BSD-2-Clause", False),
        ("BSD License", "BSD-2-Clause OR MIT", False),
        ("BSD License", "MIT OR Zlib", True),
        ("GPL-3.0", "GPL-3.0-only", False),
        ("GPL-3.0-or-later", "GPL-3.0-only", True),
        ("Dual", "Custom terms", True),
    ],
)
def test_two_fields_of_one_source(first: str, second: str, apart: bool) -> None:
    for pair in ((first, second), (second, first)):
        assert (differing(*map(_source, pair)) is not None) is apart


@pytest.mark.parametrize(
    ("field", "listed", "apart"),
    [
        # an expression that cannot be read lacks a licence
        ("MIT OR", ["MIT License"], True),
        # another variant of the one a classifier states
        ("GPL-3.0-only", ["GNU General Public License v3 or later (GPLv3+)"], True),
        ("GPL-3.0", ["GNU General Public License v3 or later (GPLv3+)"], False),
        ("Zlib", ["MIT License", "BSD License"], True),
    ],
)
def test_a_field_and_the_classifiers_of_one_source(
    field: str, listed: list[str], apart: bool
) -> None:
    ref = cm.SourceRef(label="PKG-INFO", kind=cm.KIND_CORE_METADATA)
    texts = (field, tuple(f"License :: OSI Approved :: {one}" for one in listed))
    source = source_licences([StatedLicence(text, ref) for text in texts])
    assert (differing_within(source) is not None) is apart
