# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.extract._installed_metadata`.

See also: tests/assemble/test_installed_metadata_unusable.py (the routes).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.extract._installed_metadata import unusable_metadata

pytestmark = pytest.mark.platform


def test_a_path_entry_with_no_listing_and_a_file_egg_info(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A zip file or a directory that is gone holds none; an ``.egg-info``
    file is the metadata; what is no metadata directory is passed over."""
    (tmp_path / "lib.zip").write_bytes(b"")
    site = tmp_path / "site"
    (site / "loom_dep").mkdir(parents=True)
    (site / "old-1.0.egg-info").write_bytes(b"Name: old\n")
    paths = [str(tmp_path / "lib.zip"), str(tmp_path / "gone"), str(site), str(site)]
    monkeypatch.setattr("sys.path", paths)
    assert not list(unusable_metadata("Name"))
    (found,) = list(unusable_metadata("Version"))
    assert (found.name, found.file, found.failure) == (
        "old",
        site / "old-1.0.egg-info",
        None,
    )
    assert not list(unusable_metadata("Version", "loom-dep"))
