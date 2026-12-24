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
from pitloom.extract._license_entries import LicenceOrigin, stated_licence_entry
from pitloom.extract._license_root_list import noted
from pitloom.extract._license_root_read import RootLicence, RootRead
from pitloom.extract._license_statement import StatementSource, read_statement

_LEFT_OUT = "classifiers left out: ISC License (ISCL), Zlib"
_STATED = stated_licence_entry(
    LicenceOrigin(cm.SourceRef(label="PKG-INFO", kind=cm.KIND_CORE_METADATA))
)


@pytest.mark.parametrize("entry", ["Source: PKG-INFO", _STATED], ids=["text", "claim"])
def test_the_classifiers_left_out_are_noted(entry: str) -> None:
    left_out = []
    for name in ("ISC License (ISCL)", "Zlib"):
        statement = read_statement(name, StatementSource("License"))
        assert statement is not None
        left_out.append(RootRead(statement, RootLicence(name, entry), "a list", name))
    licence = noted(RootLicence("MIT", entry), left_out)
    assert (licence.value, licence.entry) == ("MIT", f"{entry} | Note: {_LEFT_OUT}")
    if isinstance(entry, LegacyEntry):
        assert isinstance(licence.entry, LegacyEntry)
        assert licence.entry.claim.note == _LEFT_OUT
