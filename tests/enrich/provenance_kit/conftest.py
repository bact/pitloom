# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The fake kit of these tests runs on Windows too
(:func:`tests._fake_kit.install_fake_launch`), in a system temporary
directory of the test's own (``kit_dir``).

See also: :mod:`tests._fake_kit`.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from tests._fake_kit import install_fake_launch


@pytest.fixture(autouse=True)
def _fake_kit_launch(monkeypatch: pytest.MonkeyPatch) -> None:
    install_fake_launch(monkeypatch)


@pytest.fixture(name="kit_dir")
def _kit_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The fake kit's directory; the system temporary directory a test's
    own (``sys-tmp`` of its directory), so no run directory is left
    unseen (:func:`left_behind`)."""
    sys_tmp = tmp_path / "sys-tmp"
    sys_tmp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(sys_tmp))
    return tmp_path / "kit"


def left_behind(tmp_path: Path) -> list[str]:
    """What is left in the test's system temporary directory."""
    return sorted(p.name for p in (tmp_path / "sys-tmp").iterdir())
