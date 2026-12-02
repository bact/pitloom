# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :func:`pitloom.assemble.spdx3._deps_license_files.read_dist_info_text`:
only an installed file under the distribution's ``.dist-info`` is read.

See also: test_deps_license_files.py (the licence files a distribution lists).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.assemble.spdx3._deps_license_files import read_dist_info_text

from .conftest import _FakeDistribution, _FakePackagePath

pytestmark = pytest.mark.platform  # reads files below the installed tree

_TEXT = "Permission is hereby granted, free of charge.\n"


@pytest.mark.parametrize(
    ("entry", "expected"),
    [
        ("pkg-1.0.dist-info/licenses/LICENSE", _TEXT),
        ("pkg-1.0.dist-info/LICENSE", _TEXT),
        ("pkg/LICENSE", None),
        ("LICENSE", None),
        ("pkg-1.0.egg-info/LICENSE", None),
    ],
    ids=["licenses-dir", "root", "package-dir", "top-level", "egg-info"],
)
def test_only_a_file_under_the_dist_info_is_read(
    tmp_path: Path, entry: str, expected: str | None
) -> None:
    """A present file elsewhere in the installed tree is not read, whatever
    its text: ``None``, not an empty string."""
    candidate = _FakePackagePath(tmp_path, entry, _TEXT)
    dist = _FakeDistribution(tmp_path, [candidate])
    assert read_dist_info_text(candidate, dist) == expected
