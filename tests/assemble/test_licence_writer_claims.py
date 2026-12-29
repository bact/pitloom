# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the claims of the licence writers of the assembler: a
dependency's licence file (pitloom.extract._dependency_licences), read from
the entry the real writer records.

See also: ``test_deps_license_files.py`` (which files are read, and the
licence they give), ``test_licence_entry_strings.py`` (the entries as
claims the SBOM holds) and ``tests/extract/test_license_entries.py`` (the
claims of the project's own writers).
"""

from __future__ import annotations

from importlib.metadata import version
from pathlib import Path

import pytest

from pitloom.assemble.spdx3.deps_originator import (
    dependency_author_claim,
    dependency_licence_origin,
)
from pitloom.assemble.spdx3.provenance import (
    INSTALLED_DEPENDENCY_SOURCE,
)
from pitloom.core import claim as cm
from pitloom.core.claim.entry import ReadEntry
from pitloom.core.internal_error import InternalError
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._dependency_licences import (
    DependencyLicence,
    read_dependency_licences,
)
from tests._licenseid_version import UNREADABLE, licenseid_version_as

# A licence text is read from a file and a fake distribution from a directory.
pytestmark = pytest.mark.platform

_TEXTS = Path(__file__).resolve().parent.parent / "fixtures" / "license-texts"
_MIT = (_TEXTS / "attrs-26.1.0-LICENSE").read_text(encoding="utf-8")
_ENTRY = "dep-1.0.dist-info/licenses/LICENSE"
_TOOL = f"licenseid {version('licenseid')}"


def _file() -> StatedLicence:
    """The licence file of a fake installed ``dep``, as its reader gives it."""
    return StatedLicence(
        _MIT,
        cm.SourceRef(label=_ENTRY, kind=cm.KIND_PACKAGE_FILE),
        is_file=True,
        package="dep",
    )


@pytest.mark.usefixtures("licenseid_db_path")
def test_a_dependency_file_is_the_packages_own_claim() -> None:
    found = read_dependency_licences("dep", DependencyLicence(None, ""), [_file()])
    (licence,) = found.declared
    entry = licence.entry
    assert licence.value == "MIT"
    assert isinstance(entry, ReadEntry)
    (claim,) = entry.claims
    assert (claim.asserter, claim.basis) == (cm.ORIGINATOR, cm.DECLARED)
    assert (claim.method, claim.technique) == (cm.MATCHED, cm.TECHNIQUE_LICENSE_TEXT)
    assert (claim.tool, claim.package, claim.field) == (_TOOL, "dep", cm.LICENSE_FIELD)
    assert claim.source == cm.SourceRef(label=_ENTRY, kind=cm.KIND_PACKAGE_FILE)
    assert not cm.claim_problems(claim)


@pytest.mark.usefixtures("licenseid_db_path")
@pytest.mark.parametrize("found", UNREADABLE.values(), ids=list(UNREADABLE))
def test_a_dependency_file_matched_with_no_version_read(found: object) -> None:
    """LicenseID named alone, nothing raised: the claim of a match whose tool
    version cannot be read."""
    with licenseid_version_as(found):
        read = read_dependency_licences("dep", DependencyLicence(None, ""), [_file()])
    (licence,) = read.declared
    entry = licence.entry
    assert licence.value == "MIT"
    assert isinstance(entry, ReadEntry)
    assert entry.claim.tool == "licenseid"


def test_the_origin_of_a_dependency_header() -> None:
    origin = dependency_licence_origin(INSTALLED_DEPENDENCY_SOURCE, "dep")
    assert (
        origin.ref == dependency_author_claim(INSTALLED_DEPENDENCY_SOURCE, "dep").source
    )
    assert origin.package == "dep"
    with pytest.raises(InternalError, match="no source of a dependency's licence"):
        dependency_licence_origin("somewhere else", "dep")
