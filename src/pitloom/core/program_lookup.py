# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Find a program by its name in the directories ``PATH`` names and no other:
Windows' own lookup, and :func:`shutil.which` there, try the current directory
first, where the project being read may hold a program of that name.

See also: :mod:`pitloom.core.child_cwd` (where it is started).
"""

from __future__ import annotations

import os
from typing import Final

__all__ = ["path_lookup"]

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
                # It may be started in another directory.
                return os.path.abspath(candidate)
    return None
