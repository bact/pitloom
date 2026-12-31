# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`tests._finder_archives`."""

from __future__ import annotations

import importlib.metadata
import zipfile
from pathlib import Path

import pytest

from tests._finder_archives import finder_archives_closed

pytestmark = pytest.mark.platform


def test_an_archive_the_finder_opened_is_closed(tmp_path: Path) -> None:
    archive = tmp_path / "kit.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("kit-1.0.dist-info/METADATA", "Name: kit\nVersion: 1.0\n")
    with finder_archives_closed() as opened:
        found = importlib.metadata.distributions(name="kit", path=[str(archive)])
        assert [dist.version for dist in found] == ["1.0"]
        assert [one.fp is not None for one in opened] == [True]
    assert [one.fp for one in opened] == [None]
