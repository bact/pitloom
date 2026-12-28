# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Make one project file unreadable, portably or for real.

``deny`` modes, shared by the file-scan unit tests and the cross-surface
test so both exercise the same failures:

- ``"open"``: opening the file raises ``PermissionError`` (monkeypatched,
  every platform) -- as for a ``chmod 000`` file.
- ``"stat"``: ``stat()`` on it raises ``PermissionError`` (monkeypatched,
  every platform) -- as for a file under a directory without search
  permission, where ``Path.is_file()`` raises on Python 3.10-3.13 and
  returns ``False`` on 3.14.
- ``"chmod-file"``/``"chmod-dir"``: the real POSIX permission bits; only
  meaningful when :data:`POSIX_NON_ROOT` (root bypasses them).

:func:`unlistable` is the directory counterpart: ``chmod 000``, so
discovery never sees the names under it. :func:`unlistable_with` makes the
listing of a directory fail with a chosen errno (monkeypatched, every
platform, root included), e.g. ``ENOENT`` for one gone since it was found.
:func:`refused` is a file or a directory of mode 0 to every call.

See also: tests/core/models_wheel/test_models_wheel_unreadable.py,
tests/core/models_wheel/test_models_wheel_unlistable.py,
tests/test_unreadable_file_surfaces.py.
"""

from __future__ import annotations

import builtins
import errno
import io
import os
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

# Short-circuited: os.geteuid does not exist on Windows.
POSIX_NON_ROOT = sys.platform != "win32" and os.geteuid() != 0

PORTABLE_MODES = ("open", "stat")
POSIX_MODES = ("chmod-file", "chmod-dir")

_POSIX_ONLY = pytest.mark.skipif(
    not POSIX_NON_ROOT, reason="needs POSIX permissions, non-root"
)

#: pytest params for every mode, the POSIX ones skipped where meaningless.
ALL_MODES = [
    *PORTABLE_MODES,
    *(pytest.param(mode, marks=_POSIX_ONLY) for mode in POSIX_MODES),
]
#: The modes where stat() itself fails.
STAT_MODES = ["stat", pytest.param("chmod-dir", marks=_POSIX_ONLY)]


def _denied(path: str | os.PathLike[str]) -> PermissionError:
    return PermissionError(errno.EACCES, os.strerror(errno.EACCES), os.fspath(path))


@contextmanager
def deny(target: Path, mode: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Make *target* (an existing file) unreadable per *mode* for the block.

    Every mode is undone when the block exits, not at test teardown.
    """
    # abspath, not resolve()/realpath(): no syscalls, so no recursion into
    # the patched stat. tmp_path and get_wheel_files() paths are resolved.
    denied_path = os.path.abspath(target)
    if mode == "open":
        real_open = Path.open

        def _open(self: Path, *args: Any, **kwargs: Any) -> Any:
            if os.path.abspath(self) == denied_path:
                raise _denied(self)
            return real_open(self, *args, **kwargs)

        def _read_bytes(self: Path) -> bytes:
            with _open(self, "rb") as handle:
                return bytes(handle.read())

        with monkeypatch.context() as patch:
            patch.setattr(Path, "open", _open)
            # read_bytes() need not go through Path.open on every version.
            patch.setattr(Path, "read_bytes", _read_bytes)
            yield
        return
    if mode == "stat":
        real_stat = os.stat

        def _stat(path: Any, *args: Any, **kwargs: Any) -> os.stat_result:
            if (
                isinstance(path, (str, os.PathLike))
                and os.path.abspath(path) == denied_path
            ):
                raise _denied(path)
            return real_stat(path, *args, **kwargs)

        # Python 3.10's pathlib binds os.stat at import: Path.stat() and
        # Path.is_file() do not see this patch there; os.stat() callers do.
        with monkeypatch.context() as patch:
            patch.setattr(os, "stat", _stat)
            yield
        return
    locked = target if mode == "chmod-file" else target.parent
    original = locked.stat().st_mode
    # A directory keeps read (listable) but loses search: stat() of an
    # entry fails, discovery still sees the name.
    locked.chmod(0 if mode == "chmod-file" else 0o644)
    try:
        yield
    finally:
        locked.chmod(original)


@contextmanager
def unlistable(directory: Path) -> Iterator[None]:
    """``chmod 000`` *directory* for the block. Needs :data:`POSIX_NON_ROOT`."""
    original = directory.stat().st_mode
    directory.chmod(0)
    try:
        yield
    finally:
        directory.chmod(original)


@contextmanager
def unlistable_with(
    directory: Path, code: int, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    """Listing *directory* (``os.scandir``, which ``os.walk`` calls) raises
    ``OSError(code)`` for the block; any other directory lists as usual."""
    denied_path = os.path.abspath(directory)
    real_scandir = os.scandir

    def _scandir(path: Any = ".") -> Any:
        if isinstance(path, (str, os.PathLike)) and (
            os.path.abspath(path) == denied_path
        ):
            sys.audit("os.scandir", path)  # as the real one, before it opens
            raise OSError(code, os.strerror(code), os.fspath(path))
        return real_scandir(path)

    with monkeypatch.context() as patch:
        patch.setattr(os, "scandir", _scandir)
        yield


def _case_rule(target: Path) -> Callable[[str], str]:
    """How to compare a path with *target*'s: without its letter case where
    the file system finds *target* by another one (macOS, Windows)."""
    other = target.with_name(target.name.swapcase())
    if other.name != target.name and other.exists() and other.samefile(target):
        return str.lower
    return str


@contextmanager
def refused(
    target: Path, monkeypatch: pytest.MonkeyPatch, *, unseen: bool = False
) -> Iterator[None]:
    """The system refuses *target* for the block as it does one of mode 0,
    by every call Pitloom and the libraries it runs make: a file does not
    open; a directory is not listed, and nothing below it is opened, listed
    or looked at. *unseen*: nor is *target* itself, as in a directory without
    search permission. Every platform, root included; a file system that
    ignores letter case refuses every spelling."""
    as_named = _case_rule(target)
    denied_path = as_named(os.path.abspath(target))
    folder = os.path.isdir(target)  # below a file, nothing is there

    def _within(path: Any, *, itself: bool) -> bool:
        if not isinstance(path, (str, os.PathLike)):
            return False
        asked = as_named(os.path.abspath(path))
        below = folder and asked.startswith(denied_path + os.sep)
        return (itself and asked == denied_path) or below

    def _guard(real: Any, *, itself: bool = True, event: str | None = None) -> Any:
        def _call(*args: Any, **kwargs: Any) -> Any:
            path = args[0] if args else kwargs.get("path", ".")
            if _within(path, itself=itself):
                if event is not None:  # as the real call, before it fails
                    sys.audit(event, path)
                raise _denied(path)
            return real(*args, **kwargs)

        return _call

    with monkeypatch.context() as patch:
        patch.setattr(builtins, "open", _guard(builtins.open))
        patch.setattr(io, "open", _guard(io.open))
        # Python 3.10's pathlib binds io.open and os.stat at import.
        patch.setattr(Path, "open", _guard(Path.open))
        patch.setattr(os, "open", _guard(os.open))
        for name in ("scandir", "listdir"):
            listing = _guard(getattr(os, name), event=f"os.{name}")
            patch.setattr(os, name, listing)
        for name in ("stat", "lstat"):
            patch.setattr(os, name, _guard(getattr(os, name), itself=unseen))
        patch.setattr(Path, "stat", _guard(Path.stat, itself=unseen))
        yield
