# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Find the Model Provenance Kit's executable and refuse one that is not run:
``provenancekit`` on ``PATH``, or the file ``--provenance-kit-command`` names.
A batch file (``.bat``, ``.cmd``) is never run, and on Windows nor is any
file whose name does not end in ``.exe``; elsewhere a named file without
execute permission is not either. A scan asked for with no kit to run stops
the run: none is found, or the one found is refused.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (its caller).
"""

from __future__ import annotations

import ntpath
import os
import posixpath
from shutil import which
from typing import Final

from pitloom.core.given_path import given_spelling
from pitloom.messages.provenance_kit import (
    kit_command_refused,
    kit_missing,
    kit_on_path_refused,
)
from pitloom.messages.targets import input_not_found

__all__ = ["KIT_PROGRAM", "executable_refusal", "find_kit"]

#: The kit's executable, as ``PATH`` names it.
KIT_PROGRAM: Final = "provenancekit"
#: What a missing ``--provenance-kit-command`` is named as.
_COMMAND_KIND: Final = "provenance kit command"

#: The suffixes of a batch file, which Windows runs through ``cmd.exe``.
_BATCH_SUFFIXES: Final = frozenset({".bat", ".cmd"})
#: Why an executable is not run as the kit.
_BATCH: Final = (
    "a .bat or .cmd file, which Windows runs through cmd.exe, where an operand "
    "could run a command"
)
_NOT_EXE: Final = (
    "not an .exe file, the one kind Windows runs as named (it adds .exe to a "
    "name without a suffix)"
)
_NOT_EXECUTABLE: Final = "no execute permission"


def _on_search_path(found: str) -> bool:
    """Whether the directory of *found* is one of ``PATH``'s: Windows'
    lookup tries the current directory first, where a project being scanned
    may hold a ``provenancekit.exe`` of its own."""
    folder = os.path.normcase(os.path.abspath(os.path.dirname(found)))
    entries = os.environ.get("PATH", os.defpath).split(os.pathsep)
    return any(
        entry and os.path.normcase(os.path.abspath(entry)) == folder
        for entry in entries
    )


def executable_refusal(path: str, *, windows: bool = os.name == "nt") -> str | None:
    """Why the file *path* is not run as the kit, or ``None`` when it may
    be: a batch file (``.bat``, ``.cmd``, in any letter case, its name's
    trailing dots and spaces ignored, as Windows ignores them), on every
    operating system, so a command line means the same everywhere (Cygwin
    and MSYS2, ``posix`` to Python, run one through ``cmd.exe`` too); with
    *windows* (default: on Windows), any name not ending in ``.exe``, which
    Windows would run as another file (``kit`` as ``kit.exe``), through
    another program, or not at all (``kit.exe::$DATA``)."""
    paths = ntpath if windows else posixpath
    name = paths.basename(path).rstrip(". ")
    suffix = paths.splitext(name)[1].lower()
    if suffix in _BATCH_SUFFIXES:
        return _BATCH
    if windows and suffix != ".exe":
        return _NOT_EXE
    return None


def _named_refusal(path: str, *, windows: bool = os.name == "nt") -> str | None:
    """Why the named file *path* is not run as the kit, or ``None``: what
    :func:`executable_refusal` says, else, with *windows* false, a file
    without execute permission for this process (``os.access``; Windows
    does not keep that permission, and runs an ``.exe`` it can read)."""
    why = executable_refusal(path, windows=windows)
    if why is None and not windows and not os.access(path, os.X_OK):
        why = _NOT_EXECUTABLE
    return why


def find_kit(command: str | os.PathLike[str] | None) -> str:
    """The kit's executable, as an absolute path: the file *command* names
    (``--provenance-kit-command``), else ``provenancekit`` in a ``PATH``
    directory (on Windows, not one found only in the current directory).

    Raises:
        pitloom.messages.CodedFileNotFoundError: *command* names no regular
            file (``input-not-found``), or, *command* ``None``, no
            ``provenancekit`` is on ``PATH`` (``provenance-kit-missing``).
        pitloom.messages.CodedValueError: The file *command* names, or the
            one on ``PATH``, is not run: :func:`executable_refusal`, or a
            named file without execute permission
            (``provenance-scan-unusable/kit-command``).
    """
    if command is not None:
        path = os.fspath(command)
        if not os.path.isfile(path):  # never raises
            raise input_not_found(_COMMAND_KIND, given_spelling(command))
        why = _named_refusal(path)
        if why is not None:
            raise kit_command_refused(os.fspath(given_spelling(command)), why)
        return os.path.abspath(path)
    found = which(KIT_PROGRAM)
    if found is None or not _on_search_path(found):
        raise kit_missing()
    why = executable_refusal(found)
    if why is not None:
        raise kit_on_path_refused(found, why)
    return os.path.abspath(found)
