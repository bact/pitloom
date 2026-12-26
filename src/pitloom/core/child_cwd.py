# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where Pitloom starts a program that is not given the scanned project to
run: an empty directory, never the current one. Python takes modules from the
current directory (``-m``, ``-c``, an empty entry of ``PYTHONPATH``, before
any code can take it off ``sys.path``), and git the settings of a repository
there, which can name a program to run; so does whatever the program itself
starts.

See also: :mod:`pitloom.core.program_lookup` (which program is started) and
:mod:`pitloom.core._models_wheel_build_subprocess` (a build, the one child
that runs the project's own code).
"""

from __future__ import annotations

import os
import tempfile

__all__ = ["empty_dir", "python_environ"]

#: Variables that name an environment's directory, for ``pipdeptree``.
_DIRECTORIES = ("VIRTUAL_ENV", "CONDA_PREFIX")


def empty_dir() -> tempfile.TemporaryDirectory[str]:
    """A new empty directory of this user's alone, removed at the end of the
    ``with`` block that it is entered by."""
    return tempfile.TemporaryDirectory(
        prefix="pitloom-cwd-", ignore_cleanup_errors=True
    )


def _is_current(path: str) -> bool:
    try:
        return os.path.samefile(path, os.curdir)
    except OSError:
        return False


def python_environ() -> dict[str, str]:
    """The environment of an interpreter started in :func:`empty_dir`: this
    process's, with no entry of ``PYTHONPATH`` that is the current directory
    (an empty one is), and each relative path made absolute, as it would
    name another directory there.

    Raises:
        OSError: One is relative, and the current directory is gone.
    """
    env = dict(os.environ)
    for name in _DIRECTORIES:
        if env.get(name):
            env[name] = os.path.abspath(env[name])
    entries = env.pop("PYTHONPATH", "").split(os.pathsep)
    kept = [os.path.abspath(one) for one in entries if one and not _is_current(one)]
    if kept:
        env["PYTHONPATH"] = os.pathsep.join(kept)
    return env
