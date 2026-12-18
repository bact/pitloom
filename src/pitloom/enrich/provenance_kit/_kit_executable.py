# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Find the Model Provenance Kit's executable and refuse one that is not run:
``provenancekit`` on ``PATH``, or what ``--provenance-kit-command`` names: a
file by its path (one with a directory separator, ``./kit``), or a program
by its bare name, looked up on ``PATH`` as ``provenancekit`` is. The lookup
is this module's own (:func:`path_lookup`), over the directories ``PATH``
names and no other: never the current directory because a model's project
is there (Windows' own lookup, and ``shutil.which`` on Windows, try it
first). A batch file (``.bat``, ``.cmd``) is never run, and on Windows nor is any
file whose name does not end in ``.exe``; elsewhere a named file without
execute permission is not either. A scan asked for with no kit to run stops
the run: none is found, or the one found is refused.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (its caller).
"""

from __future__ import annotations

import ntpath
import os
import posixpath
from typing import Final

from pitloom.core.given_path import given_spelling
from pitloom.messages.provenance_kit import (
    kit_command_refused,
    kit_missing,
    kit_on_path_refused,
)
from pitloom.messages.targets import input_not_found

__all__ = ["KIT_PROGRAM", "executable_refusal", "find_kit", "path_lookup"]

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
_NOT_ON_PATH: Final = (
    "a name with no directory is looked up on PATH, which holds none (a file "
    "of the current directory is named with its directory, as ./NAME)"
)
#: The suffixes Windows adds to a program's name when ``PATHEXT`` is unset.
_PATHEXT: Final = (".COM", ".EXE", ".BAT", ".CMD")


def _spellings(name: str, *, windows: bool) -> list[str]:
    """The file names a lookup of the program *name* tries in a directory:
    the name itself, or with *windows* and a name ending in none of
    ``PATHEXT``'s suffixes, the name with each of them."""
    if not windows:
        return [name]
    stated = os.environ.get("PATHEXT")
    suffixes = [
        suffix
        for suffix in (_PATHEXT if stated is None else stated.split(os.pathsep))
        if suffix
    ]
    if any(name.lower().endswith(suffix.lower()) for suffix in suffixes):
        return [name]
    return [name + suffix for suffix in suffixes]


def path_lookup(name: str, *, windows: bool = os.name == "nt") -> str | None:
    """The program *name* (no directory) in the first directory of ``PATH``
    that holds it as a file this process may run; ``None`` when none does.
    Only the directories ``PATH`` names are looked in, in its order: an
    empty entry (the current directory, to a POSIX shell) is none, and the
    current directory is looked in only where ``PATH`` names it."""
    spellings = _spellings(name, windows=windows)
    # Unset is no directory: os.defpath names the current one on Windows.
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        if not entry:
            continue
        for spelling in spellings:
            candidate = os.path.join(entry, spelling)
            # isfile never raises; Windows keeps no execute permission.
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate
    return None


def _is_bare_name(command: str) -> bool:
    """Whether *command* names a program, not a file: no directory
    separator of this system in it."""
    separators = (os.sep, os.altsep) if os.altsep else (os.sep,)
    return not any(separator in command for separator in separators)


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
    """The kit's executable, as an absolute path: what *command* names
    (``--provenance-kit-command``: a file by a path with a directory or by
    a path object, a program on ``PATH`` by a bare name in a string), else
    ``provenancekit`` on ``PATH`` (:func:`path_lookup`: never one found
    only in the current directory).

    Raises:
        pitloom.messages.CodedFileNotFoundError: *command*, a path, names
            no regular file (``input-not-found``), or, *command* ``None``,
            no ``provenancekit`` is on ``PATH`` (``provenance-kit-missing``).
        pitloom.messages.CodedValueError: *command*, a bare name, is not on
            ``PATH``; or the file *command* names, or the one on ``PATH``,
            is not run: :func:`executable_refusal`, or a named file without
            execute permission (``provenance-scan-unusable/kit-command``).
    """
    if command is None:
        found = path_lookup(KIT_PROGRAM)
        if found is None:
            raise kit_missing()
        why = executable_refusal(found)
        if why is not None:
            raise kit_on_path_refused(found, why)
        return os.path.abspath(found)
    path = os.fspath(command)
    spelling = given_spelling(command)
    shown = os.fspath(spelling)
    # As typed (a path object drops a leading "./"): a path object that
    # kept no typed spelling is a path.
    if isinstance(spelling, str) and _is_bare_name(spelling):
        found = path_lookup(spelling)
        if found is None:
            raise kit_command_refused(shown, _NOT_ON_PATH)
        path = found
    elif not os.path.isfile(path):  # never raises
        raise input_not_found(_COMMAND_KIND, given_spelling(command))
    why = _named_refusal(path)
    if why is not None:
        raise kit_command_refused(shown, why)
    return os.path.abspath(path)
