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
    differing_within,
    source_licences,
)


def _source(*texts: str | tuple[str, ...]) -> SourceLicences:
    ref = cm.SourceRef(label="PKG-INFO", kind=cm.KIND_CORE_METADATA)
    return source_licences([StatedLicence(text, ref) for text in texts])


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
    assert all(field.is_broken for field in _source(first, second).fields)
    for pair in ((first, second), (second, first)):
        assert differing_within(_source(*pair)) is apart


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
        ("Dual", "MIT", False),
        ("GPL", "MIT", True),
        ("GPL", "MIT or GPL", False),
    ],
)
def test_two_fields_of_one_source(first: str, second: str, apart: bool) -> None:
    for pair in ((first, second), (second, first)):
        assert differing_within(_source(*pair)) is apart


@pytest.mark.parametrize(
    ("field", "listed", "apart"),
    [
        # an expression that cannot be read lacks a licence
        ("MIT OR", ["MIT License"], True),
        ("MIT OR UNKNOWN", ["MIT License"], True),
        # another variant of the one a classifier states
        ("GPL-3.0-only", ["GNU General Public License v3 or later (GPLv3+)"], True),
        ("GPL-3.0", ["GNU General Public License v3 or later (GPLv3+)"], False),
        ("Zlib", ["MIT License", "BSD License"], True),
        ("Dual", ["MIT License"], False),
        ("GPL", ["MIT License"], True),
        ("GPL", ["GNU General Public License v3 (GPLv3)"], False),
        ("MIT or BSD", ["MIT License", "BSD License"], False),
    ],
)
def test_a_field_and_the_classifiers_of_one_source(
    field: str, listed: list[str], apart: bool
) -> None:
    troves = tuple(f"License :: OSI Approved :: {one}" for one in listed)
    assert differing_within(_source(field, troves)) is apart
