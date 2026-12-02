# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A marker file the OS refuses to read, for
pitloom.extract.project.installed.

See also: test_installed.py for the discovery and parsing tests, and
test_installed_reconcile.py and test_installed_integration.py for the
reconcile and end-to-end cases.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.extract.project.installed import find_installed_metadata_candidate
from tests._code_records import coded, has_parts

# The test depends on how the OS reads a directory named like a file.
pytestmark = pytest.mark.platform


@pytest.mark.parametrize("quiet", [False, True], ids=["said", "quiet"])
def test_find_installed_metadata_candidate_marker_that_cannot_be_read(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, quiet: bool
) -> None:
    """A marker the OS refuses to read (a directory named ``PKG-INFO`` fails
    for every user, root included) leaves no candidate, with the warning
    unless *quiet*."""
    marker = tmp_path / "pkg.egg-info" / "PKG-INFO"
    marker.mkdir(parents=True)
    with caplog.at_level(logging.WARNING):
        result = find_installed_metadata_candidate(tmp_path, "pkg", quiet=quiet)
    assert result is None
    records = coded(caplog)
    if quiet:
        assert not records
    else:
        ((code, message),) = records
        assert code == "file-unreadable"
        assert has_parts(message, "PKG-INFO", "could not read for the project metadata")
