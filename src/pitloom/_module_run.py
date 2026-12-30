# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``python -m pitloom`` and ``loom`` without the current directory on the
import path, or on ``PATH`` by an empty entry.

Python puts it there first for ``-m``, and where an empty or relative entry of
``PYTHONPATH`` means it, so a ``json.py`` of the project Pitloom is run in would
be imported in place of the standard library's. The package imports this module
before any that imports another; what Python imports before the package
(``sitecustomize``, another ``pitloom``) is out of its reach. A directory that
``PYTHONPATH`` names in full is the user's choice and stays, as does the import
path of another program that imports Pitloom, unless its script is named
``loom`` or ``pitloom`` too.
"""

import os
import sys

_NAMES = ("pitloom", "pitloom.__main__")


def leave_current_directory() -> None:
    """Take off ``sys.path`` the current directory Python put there, and out of
    ``PATH`` an empty entry."""
    # ``-m`` until Python has found the module, then its path.
    as_module = sys.argv[:1] == ["-m"]
    if as_module:
        if not _runs_pitloom(sys.orig_argv[1:]):
            return
    elif not _is_console_script(sys.argv[:1]):
        return
    _leave_empty_path_entries()
    try:
        current = os.getcwd()
    except OSError:  # It is gone.
        return
    if as_module and not sys.flags.isolated and not _safe_path():
        if sys.path[:1] == [current]:
            del sys.path[0]
    if not sys.flags.ignore_environment and _means_current(current):
        sys.path[:] = [one for one in sys.path if one not in (current, "", ".")]


def _leave_empty_path_entries() -> None:
    """Take out of ``PATH`` its empty entries, which mean the current directory:
    a library Pitloom imports starts ``uname`` by name."""
    path = os.environ.get("PATH")
    if path is None or "" not in path.split(os.pathsep):
        return
    kept = os.pathsep.join(filter(None, path.split(os.pathsep)))
    if kept:
        os.environ["PATH"] = kept
    else:  # An empty PATH is the current directory; none is the system's.
        del os.environ["PATH"]


def _safe_path() -> bool:
    """Whether Python put nothing first (``-P``, from Python 3.11)."""
    return bool(getattr(sys.flags, "safe_path", False))


def _runs_pitloom(options: list[str]) -> bool:
    """Whether the command line *options* of Python run ``-m pitloom``, written
    apart or in one word (``-mpitloom``, ``-Bm pitloom``)."""
    for index, option in enumerate(options):
        if option.startswith("-") and not option.startswith("--"):
            before, found, name = option.partition("m")
            if found and "X" not in before and "W" not in before:
                return (name or "".join(options[index + 1 : index + 2])) in _NAMES
    return False


def _is_console_script(program: list[str]) -> bool:
    """Whether *program* (``sys.argv[0]``, if any) is ``loom`` or ``pitloom``."""
    name = os.path.basename("".join(program)).lower()
    return name.removesuffix(".exe") in ("loom", "pitloom")


def _means_current(current: str) -> bool:
    """Whether ``PYTHONPATH`` has the directory *current* as an empty or relative
    entry, and not in full too."""
    entries = os.environ.get("PYTHONPATH", "").split(os.pathsep)
    if entries == [""]:  # Not set.
        return False
    named = {os.path.isabs(one) for one in entries if os.path.abspath(one) == current}
    return named == {False}


leave_current_directory()
