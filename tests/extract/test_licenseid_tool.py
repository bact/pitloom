# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.extract._licenseid_tool: LicenseID's version as the
``Tool`` of a match, and every writer of a match when that version cannot
be read (no ``Tool``, nothing raised, nothing said).

See also: ``test_license_entries.py`` (the claims with a version read,
and the two fronts compared) and
``tests/assemble/test_licence_writer_claims.py`` (a dependency's file).
"""

from __future__ import annotations

from importlib.metadata import version
from pathlib import Path

import pytest
from pyproject_metadata import License

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ReadEntry
from pitloom.core.internal_error import InternalError
from pitloom.core.project import ProjectMetadata
from pitloom.extract._license import (
    apply_in_package_license_files,
)
from pitloom.extract._license_entries import file_origin, matched_claim
from pitloom.extract._licenseid_tool import (
    LICENSEID,
    licenseid_tool,
    licenseid_version,
    names_version,
)
from pitloom.extract.project._pyproject_license import stated_pyproject_license
from tests._licenseid_version import UNREADABLE, licenseid_version_as

# A licence text is read from a file.
pytestmark = pytest.mark.platform

_TEXTS = Path(__file__).resolve().parent.parent / "fixtures" / "license-texts"
_MIT = (_TEXTS / "attrs-26.1.0-LICENSE").read_text(encoding="utf-8")
_INSTALLED = version("licenseid")

unreadable = pytest.mark.parametrize("found", UNREADABLE.values(), ids=list(UNREADABLE))


def test_the_installed_version_is_the_tool() -> None:
    assert LICENSEID == "licenseid"
    assert licenseid_version() == _INSTALLED
    assert licenseid_tool() == f"licenseid {_INSTALLED}"
    assert names_version(licenseid_tool())


def test_a_version_read_is_looked_up_once() -> None:
    with licenseid_version_as("9.9.9") as lookup:
        assert licenseid_tool() == "licenseid 9.9.9"
        assert licenseid_version() == "9.9.9"
        lookup.assert_called_once_with("licenseid")
    assert licenseid_version() == _INSTALLED


@unreadable
def test_an_unreadable_version_is_no_tool_and_not_kept(
    found: object, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    """Nothing is raised or said; the claim's tool is the name alone; the
    failure is looked up again, never kept."""
    with licenseid_version_as(found) as lookup:
        assert licenseid_version() is None
        assert licenseid_tool() == "licenseid"
        assert not names_version(licenseid_tool())
        assert lookup.call_count == 3
        lookup.side_effect = None
        lookup.return_value = "1.2"
        assert licenseid_version() == "1.2"
    assert not caplog.records
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize(
    "error", [InternalError("a bug"), ValueError("other")], ids=["internal", "value"]
)
def test_an_error_that_is_no_unreadable_version_is_raised(error: Exception) -> None:
    """Only the named errors are a version not read: a programming error
    (a ``ValueError``) is not taken for one."""
    with licenseid_version_as(error), pytest.raises(type(error)):
        licenseid_version()


def _assert_names_the_tool_alone(entry: str | None) -> None:
    assert isinstance(entry, ReadEntry)
    assert (entry.claim.method, entry.claim.tool) == (cm.MATCHED, "licenseid")
    assert not cm.claim_problems(entry.claim)


@unreadable
def test_a_project_file_matched_with_no_version_read(found: object) -> None:
    metadata = ProjectMetadata(name="p")
    with licenseid_version_as(found):
        apply_in_package_license_files(
            metadata, {"LICENSE": _MIT.encode()}, "p.tar.gz", project="p.tar.gz"
        )
    assert metadata.license_name == "MIT"
    _assert_names_the_tool_alone(metadata.provenance["license"])


@unreadable
@pytest.mark.parametrize(
    "table",
    [
        License(text=_MIT, file=None),
        License(text=_MIT, file=Path("LICENCE.md")),
        "file-read",
    ],
    ids=["text-table", "file-as-text", "file-read"],
)
def test_a_manifest_table_matched_with_no_version_read(
    tmp_path: Path, found: object, table: object
) -> None:
    where = None
    if table == "file-read":
        (tmp_path / "LICENCE.md").write_text(_MIT, encoding="utf-8")
        table, where = License(text="", file=tmp_path / "LICENCE.md"), tmp_path
    with licenseid_version_as(found):
        licence, entry = stated_pyproject_license(table, [], where)
    assert licence == "MIT"
    _assert_names_the_tool_alone(entry)


def test_a_matched_claim_names_the_tool_alone_with_no_version_read() -> None:
    with licenseid_version_as(UNREADABLE["not-installed"]):
        claim = matched_claim(file_origin("LICENSE"))
    assert claim.tool == "licenseid"
    assert not cm.claim_problems(claim)
