# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where Pitloom starts a program that is not given the scanned project to
run: an empty directory, never the current one. Python takes modules from the
current directory (``-m``, ``-c``, an empty entry of ``PYTHONPATH``, before
any code can take it off ``sys.path``), and git the settings of a repository
there, which can name a program to run. What the program itself starts gets
the empty directory too.

See also: :mod:`pitloom.core.program_lookup` (which program is started) and
:mod:`pitloom.core._models_wheel_build_subprocess` (a build, the one child
that runs the project's own code).
"""

from __future__ import annotations

import os
import re
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from time import monotonic, sleep
from typing import Final

from pitloom.core import temp_dirs
from pitloom.core.internal_error import reraise_internal
from pitloom.core.program_lookup import path_entries

__all__ = ["child_environ", "empty_dir", "full_path"]

_RETRY_SECONDS: Final = 0.05
#: A path up to its last ``..``.
_TO_PARENT_RE: Final = re.compile(r".*/\.\.(?=/|\Z)", re.DOTALL)
#: How Windows writes a device's name in full.
_DEVICE: Final = "\\\\.\\"
#: Variables of the programs Pitloom starts that name one file or directory.
_PATHS: Final = (
    "CONDA_PREFIX",
    "CURL_CA_BUNDLE",
    "GIT_CONFIG_GLOBAL",
    "GIT_CONFIG_SYSTEM",
    "GIT_SSL_CAINFO",
    "GIT_SSL_CAPATH",
    "GIT_SSL_CERT",
    "GIT_SSL_KEY",
    "HOME",
    "PYTHONHOME",
    "PYTHONUSERBASE",
    "SSL_CERT_DIR",
    "SSL_CERT_FILE",
    "VIRTUAL_ENV",
    "XDG_CONFIG_HOME",
)
#: Those that name a program: a bare name is looked up on ``PATH``.
_PROGRAMS: Final = ("GIT_ASKPASS", "SSH_ASKPASS")
#: Those that list directories.
_LISTS: Final = ("PATH", "PYTHONPATH")


@contextmanager
def empty_dir() -> Iterator[str]:
    """A new empty directory of this user's alone, removed at the end of the
    block; where none can be made (a read-only container), the directory of
    the interpreter Pitloom runs in, which no scanned project writes to."""
    try:
        path = tempfile.mkdtemp(prefix="pitloom-cwd-")
    except OSError:
        yield os.path.dirname(os.path.abspath(sys.executable))
        return
    try:
        yield path
    finally:
        # Not TemporaryDirectory: its ignore_cleanup_errors recurses without
        # end on Python 3.10 (Windows) while a killed program holds the
        # directory. One still held after the wait stays, empty.
        deadline = monotonic() + temp_dirs.KILLED_TREE_PATIENCE_SECONDS
        temp_dirs.rmtree(path, ignore_errors=True)
        while os.path.lexists(path) and monotonic() < deadline:
            sleep(_RETRY_SECONDS)
            temp_dirs.rmtree(path, ignore_errors=True)


def _is_current(entry: str) -> bool:
    """Whether *entry* of a list means whatever directory is the current one.
    One that names it in full is the user's own choice of a directory; one
    that comes to it another way (``C:`` on Windows, ``../here``) is not."""
    if not entry:
        return True
    if os.path.normpath(entry) == os.curdir:
        # Not by its text alone: a ``..`` after a link comes to another one.
        try:
            return os.path.realpath(entry) == os.path.realpath(os.curdir)
        except OSError:  # the current directory is gone
            return True
    if os.path.isabs(entry) or entry[0] in "/\\":
        return False
    try:
        return os.path.samefile(entry, os.curdir)
    except (OSError, ValueError) as exc:
        reraise_internal(exc)
        return False


def full_path(path: str) -> str:
    """*path* made absolute, up to its last ``..`` as the system reads it:
    after a symbolic link that is the parent of the link's target, which no
    text shows, and Python drops the two names from its own path as text.
    What follows it keeps its links (an environment's interpreter is one).
    Windows drops them as text itself.

    Raises:
        OSError: *path* is relative, and the current directory is gone.
    """
    found = _TO_PARENT_RE.match(path)
    if found is not None and os.name != "nt":
        path = os.path.realpath(found[0]) + path[found.end() :]
    return os.path.abspath(path)


def _in_full(path: str) -> str:
    """:func:`full_path` of *path*, ``\\tools`` with the current drive on
    Windows; one that starts with ``/`` and has no ``..`` stays as it is, as
    ``/dev/null`` and Git Bash's ``/c/Users`` are no drive's to Windows, and
    so does a Windows device (``nul``), which is in no directory: git cannot
    open the ``\\\\.\\nul`` it is in full."""
    if path[0] == "/" and (os.name == "nt" or "/.." not in path):
        return path
    full = full_path(path)
    return path if full.startswith(_DEVICE) else full


def _entries(name: str, value: str, windows: bool) -> list[str]:
    """The entries of the list *value* of the variable *name*. *windows* drops
    the spaces that end a path; only ``PATH`` may quote an entry there."""
    if name == "PATH":
        found = path_entries(value, windows=windows)
    else:
        found = value.split(os.pathsep)
    return [one.rstrip(" ") for one in found] if windows else found


def child_environ(*, windows: bool = os.name == "nt") -> dict[str, str]:
    """This process's environment for a program started in :func:`empty_dir`:
    ``PATH`` and ``PYTHONPATH`` without an entry that is empty, ``.`` or another
    relative spelling of the current directory, and the relative paths of the
    variables above made absolute, as they would name others there.

    Raises:
        OSError: One is relative, and the current directory is gone.
    """
    env = dict(os.environ)
    for name in (*_PATHS, *_PROGRAMS):
        value = env.get(name)
        if value and (name in _PATHS or os.path.dirname(value)):
            env[name] = _in_full(value)
    for name in _LISTS:
        entries = _entries(name, env.pop(name, ""), windows)
        kept = [_in_full(one) for one in entries if not _is_current(one)]
        # An entry that holds the separator can be written in quotes only.
        if windows and name == "PATH":
            kept = [f'"{one}"' if os.pathsep in one else one for one in kept]
        kept = [one for one in kept if os.pathsep not in one or one[0] == '"']
        if kept:
            env[name] = os.pathsep.join(kept)
    return env
