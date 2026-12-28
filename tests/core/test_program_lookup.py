# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a program is looked up: ``PATH`` alone.

See also: tests/enrich/provenance_kit/test_kit_executable.py (the spellings).
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from pitloom.core.program_lookup import path_lookup

pytestmark = pytest.mark.platform


@pytest.mark.parametrize("windows", [False, True])
def test_a_program_in_the_current_directory_is_not_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, windows: bool
) -> None:
    for name in ("git", "git.exe", "git.EXE"):
        (tmp_path / name).write_bytes(b"")
        (tmp_path / name).chmod(0o755)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", os.pathsep.join(["", str(tmp_path / "none")]))
    assert path_lookup("git", windows=windows) is None


def test_a_relative_directory_of_path_is_named_in_full(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It is started in another directory."""
    (tmp_path / "bin").mkdir()
    program = tmp_path / "bin" / "git"
    program.write_bytes(b"")
    program.chmod(0o755)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", "bin")
    found = path_lookup("git", windows=False)
    assert found is not None and os.path.isabs(found)
    assert os.path.samefile(found, program)
