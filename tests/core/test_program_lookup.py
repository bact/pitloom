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

from pitloom.core.program_lookup import path_entries, path_lookup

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


@pytest.mark.parametrize(
    ("given", "windows", "expected"),
    [
        ('"a b"|c', True, ["a b", "c"]),
        ('x|"a|b"|c', True, ["x", "a|b", "c"]),
        ('a"|"b', True, ["a|b"]),
        ('a"|b|c', True, ["a", "b", "c"]),
        ('"a|b"|c"|d', True, ["a|b", "c", "d"]),
        ("", True, [""]),
        ('"a|b"', False, ['"a', 'b"']),
    ],
    ids="quoted separator inside odd odd-after-a-pair empty posix".split(),
)
def test_the_entries_of_path(given: str, windows: bool, expected: list[str]) -> None:
    found = path_entries(given.replace("|", os.pathsep), windows=windows)
    assert found == [one.replace("|", os.pathsep) for one in expected]


def test_a_quoted_directory_of_path_is_looked_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """By Windows; elsewhere the quotes are of its name."""
    program = tmp_path / "a b" / "git.exe"
    program.parent.mkdir()
    program.write_bytes(b"")
    program.chmod(0o755)
    monkeypatch.setenv("PATH", f'"{program.parent}"')
    assert path_lookup("git.exe", windows=True) == str(program)
    assert path_lookup("git.exe", windows=False) is None
