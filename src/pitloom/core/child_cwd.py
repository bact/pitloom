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
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from time import monotonic, sleep
from typing import Final

from pitloom.core import temp_dirs

__all__ = ["child_environ", "empty_dir"]

_RETRY_SECONDS: Final = 0.05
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
    One that names it in full is the user's own choice of a directory."""
    return not entry or os.path.normpath(entry) == os.curdir


def _in_full(path: str) -> str:
    """*path* made absolute; one that starts at a root stays as it is, as
    ``/dev/null`` and Git Bash's ``/c/Users`` are no drive's to Windows, and
    so does a Windows device (``nul``), which is in no directory: git cannot
    open the ``\\\\.\\nul`` it is in full."""
    full = path if path[0] in "/\\" else os.path.abspath(path)
    return path if full.startswith(_DEVICE) else full


def child_environ() -> dict[str, str]:
    """This process's environment for a program started in :func:`empty_dir`:
    ``PATH`` and ``PYTHONPATH`` without an entry that is empty or ``.`` (the
    current directory), and the relative paths of the variables above made
    absolute, as they would name others there.

    Raises:
        OSError: One is relative, and the current directory is gone.
    """
    env = dict(os.environ)
    for name in (*_PATHS, *_PROGRAMS):
        value = env.get(name)
        if value and (name in _PATHS or os.path.dirname(value)):
            env[name] = _in_full(value)
    for name in _LISTS:
        entries = env.pop(name, "").split(os.pathsep)
        kept = [_in_full(one) for one in entries if not _is_current(one)]
        if kept:
            env[name] = os.pathsep.join(kept)
    return env
