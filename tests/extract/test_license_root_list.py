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

from pitloom.core import claim as cm
from pitloom.core.claim.entry import LegacyEntry
from pitloom.extract._license_entries import LicenceOrigin, stated_licence_entry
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
