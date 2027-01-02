# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A marker file the OS refuses to read, or that is over its cap, for
pitloom.extract.project.installed.

See also: test_installed.py for the discovery and parsing tests, and
test_installed_reconcile.py and test_installed_integration.py for the
reconcile and end-to-end cases.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core import wheel_dist_info
from pitloom.extract._core_metadata import CoreMetadataSource
from pitloom.extract.project.installed import (
    find_installed_metadata_candidate,
    read_installed_metadata,
)
from tests._code_records import coded, has_parts
from tests._fifo import CAN_FIFO, call_beside_fifo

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


_MARKER = b"Metadata-Version: 2.1\nName: pkg\nVersion: 1.0\n\nText.\n"


@pytest.mark.parametrize("quiet", [False, True], ids=["said", "quiet"])
@pytest.mark.parametrize("over", [0, 1], ids=["at-the-cap", "over"])
def test_a_marker_over_the_cap_is_no_candidate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    over: int,
    quiet: bool,
) -> None:
    """Its description counts: the file is read whole. A file grown since it
    was found is as one that cannot be read."""
    monkeypatch.setattr(wheel_dist_info, "MAX_METADATA_BYTES", len(_MARKER) - over)
    marker = tmp_path / "pkg.egg-info" / "PKG-INFO"
    marker.parent.mkdir()
    marker.write_bytes(_MARKER)
    with caplog.at_level(logging.WARNING):
        found = find_installed_metadata_candidate(tmp_path, "pkg", quiet=quiet)
        source = CoreMetadataSource("PKG-INFO", "pkg.egg-info")
        read = read_installed_metadata(marker, source, quiet=quiet)
    assert (found is None) is (read is None) is bool(over)
    records = coded(caplog)
    assert len(records) == (2 if over and not quiet else 0)
    for code, message in records:
        assert code == "over-cap"
        assert message.endswith(
            f"larger than the {len(_MARKER) - 1}-byte installed-metadata cap; not read"
        )
        assert "PKG-INFO" in message


@pytest.mark.skipif(not CAN_FIFO, reason="no FIFO on this system")
def test_a_marker_that_is_a_fifo_is_not_waited_for(tmp_path: Path) -> None:
    folder = tmp_path / "pkg.egg-info"
    folder.mkdir()
    waited, found = call_beside_fifo(
        folder / "PKG-INFO",
        lambda: find_installed_metadata_candidate(tmp_path, "pkg", quiet=True),
    )
    assert not waited and found == [None]
