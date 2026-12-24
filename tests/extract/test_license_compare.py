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
    both_told_apart,
    differing,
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
        ("BSD", "GPL", True),
        ("GPL", "GPL license", False),
        ("Dual", "GPL", False),
        ("UNKNOWN", "GPL", False),
    ],
)
def test_two_that_name_no_spdx_licence(first: str, second: str, apart: bool) -> None:
    for pair in ((first, second), (second, first)):
        assert both_told_apart(*map(_source, pair)) is apart
