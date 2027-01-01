# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.path_probe`.

See also: tests/_unreadable.py, tests/core/models_wheel/test_models_wheel_unreadable.py.
"""

from __future__ import annotations

import errno
import os
from pathlib import Path

import pytest

from pitloom.core.path_probe import (
    entry_is,
    is_missing_errno,
    is_regular_file,
    is_special_file,
)
from tests._unreadable import ALL_MODES, STAT_MODES, deny


class TestIsMissingErrno:
    """is_missing_errno() must classify both POSIX errno and Windows
    winerror the way Path.exists()/is_file() do internally, so a stat()
    failure is never misreported as "missing" on either platform."""

    def test_posix_missing_errno_is_missing(self) -> None:
        exc = FileNotFoundError(errno.ENOENT, "No such file or directory")
        assert is_missing_errno(exc) is True

    def test_posix_permission_errno_is_not_missing(self) -> None:
        exc = PermissionError(errno.EACCES, "Permission denied")
        assert is_missing_errno(exc) is False

    def test_windows_missing_winerror_is_missing(self) -> None:
        """Windows reports "not found" via winerror, not errno -- a real
        FileNotFoundError raised on Windows carries winerror 2/3/21
        depending on cause; 21 (ERROR_NOT_READY, used for a bad drive/UNC
        path) is one of pathlib's own recognised "missing" codes."""
        exc = OSError("The device is not ready")
        exc.winerror = 21  # type: ignore[attr-defined]
        assert is_missing_errno(exc) is True

    def test_windows_non_missing_winerror_is_not_missing(self) -> None:
        exc = OSError("Access is denied")
        exc.winerror = 5  # type: ignore[attr-defined]
        assert is_missing_errno(exc) is False

    def test_windows_real_file_not_found_has_both_errno_and_winerror(self) -> None:
        """A real Windows FileNotFoundError carries BOTH errno=ENOENT and a
        winerror (typically 2/3, ERROR_FILE_NOT_FOUND/ERROR_PATH_NOT_FOUND)
        -- neither of which is in STAT_MISSING_WINERRORS (21/123/1921,
        the codes errno alone doesn't already cover). The errno check must
        still run once winerror is set; short-circuiting on "winerror is not
        None" would misclassify this, the most common not-found case on
        Windows, as "not missing"."""
        exc = FileNotFoundError(errno.ENOENT, "The system cannot find the file")
        exc.winerror = 2  # type: ignore[attr-defined]
        assert is_missing_errno(exc) is True


class TestIsRegularFile:
    """Tests for is_regular_file()."""

    def test_regular_file(self, tmp_path: Path) -> None:
        path = tmp_path / "a.txt"
        path.write_text("a", encoding="utf-8")
        assert is_regular_file(path) is True

    def test_directory_is_not_regular(self, tmp_path: Path) -> None:
        assert is_regular_file(tmp_path) is False

    def test_missing_is_false(self, tmp_path: Path) -> None:
        assert is_regular_file(tmp_path / "missing") is False

    def test_under_a_regular_file_is_false(self, tmp_path: Path) -> None:
        path = tmp_path / "a.txt"
        path.write_text("a", encoding="utf-8")
        assert is_regular_file(path / "child") is False

    @pytest.mark.parametrize("mode", STAT_MODES)
    def test_stat_denied_raises(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
    ) -> None:
        """Unlike Path.is_file() on Python 3.14, which returns False."""
        path = tmp_path / "locked" / "a.txt"
        path.parent.mkdir()
        path.write_text("a", encoding="utf-8")
        with deny(path, mode, monkeypatch), pytest.raises(PermissionError):
            is_regular_file(path)


@pytest.mark.parametrize("mode", ALL_MODES)
def test_deny_is_undone_when_its_block_exits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    """The shared helper denies inside its block only."""
    path = tmp_path / "locked" / "a.txt"
    path.parent.mkdir()
    path.write_text("a", encoding="utf-8")
    with deny(path, mode, monkeypatch), pytest.raises(PermissionError):
        # Either failure a real denial gives.
        is_regular_file(path)
        path.read_bytes()
    assert is_regular_file(path)
    assert path.read_bytes() == b"a"


@pytest.mark.parametrize(
    ("number", "answer"),
    [(errno.ELOOP, False), (errno.ENOENT, False), (errno.EIO, None)],
)
def test_an_entry_that_leads_nowhere_is_no_file(
    number: int, answer: bool | None
) -> None:
    """A loop is as a dangling link; a refusal (``None`` here) raises."""

    def ask(*, follow_symlinks: bool) -> bool:
        assert follow_symlinks
        raise OSError(number, os.strerror(number))

    if answer is None:
        with pytest.raises(OSError):
            entry_is(ask, follow_symlinks=True)
    else:
        assert entry_is(ask, follow_symlinks=True) is answer


def test_a_special_file_is_neither_file_directory_nor_missing(tmp_path: Path) -> None:
    (tmp_path / "f").write_bytes(b"")
    paths = [tmp_path, tmp_path / "f", tmp_path / "f" / "x", tmp_path / "a\0b"]
    assert not any(map(is_special_file, paths))
    if hasattr(os, "mkfifo"):
        os.mkfifo(tmp_path / "p")  # pylint: disable=no-member
        assert is_special_file(tmp_path / "p")
        assert is_special_file(os.devnull)
