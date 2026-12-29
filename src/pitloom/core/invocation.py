# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim of a value taken from how Pitloom was started: what the user
typed, an ordinary claim of the SBOM's author (``sbom-author``,
``declared``) whose source is that invocation.

On the command line the source is ``command line``, kind ``config``, at
the argument's name as the command's parser names it. Called as a library
it is the caller, kind ``caller``, labelled as the loom library labels its
caller: the calling script's path from the current directory
(:func:`pitloom._loom_caller.cwd_relative_label`). The GitHub Action runs
the command line, so its runs are the command line's.

See also: :mod:`pitloom.messages` (:func:`~pitloom.messages.current_surface`,
which says which surface runs).
"""

from __future__ import annotations

import functools
import inspect
import os
from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path, PurePath
from typing import Final, ParamSpec, TypeVar

from pitloom._loom_caller import cwd_relative_label
from pitloom.core import claim as cm
from pitloom.core.internal_error import InternalError
from pitloom.messages import SURFACE_CLI, current_surface

__all__ = [
    "COMMAND_LINE",
    "TARGET_ARGUMENT",
    "called_by_script",
    "caller_claim",
    "find_caller_file",
    "invocation_claim",
    "run_within",
    "under",
]

_P = ParamSpec("_P")
_R = TypeVar("_R")

#: The label of a value typed on the command line.
COMMAND_LINE: Final = "command line"
#: The name of a command's positional target, as its parser names it.
TARGET_ARGUMENT: Final = "target"
#: The package directory: a frame of code under it is Pitloom's own.
_PACKAGE_DIR: Final = Path(__file__).resolve().parents[1]


def run_within(
    block: Callable[[], AbstractContextManager[None]],
) -> Callable[[Callable[_P, _R]], Callable[_P, _R]]:
    """A decorator: each call of the function runs in a new *block*. Not
    ``@block()``, the block as its own decorator: the frame that leaves on
    the stack is ``contextlib``'s, which :func:`find_caller_file` would take
    for the code that called Pitloom."""

    def _decorate(function: Callable[_P, _R]) -> Callable[_P, _R]:
        @functools.wraps(function)
        def _in_block(*args: _P.args, **kwargs: _P.kwargs) -> _R:
            with block():
                return function(*args, **kwargs)

        return _in_block

    return _decorate


def under(path: PurePath, root: PurePath) -> bool:
    """Whether *path* lies under *root*, compared as their flavour compares
    (on Windows a drive letter and a name in any letter case, either
    separator); both made absolute and resolved by the caller."""
    return path.is_relative_to(root)


@functools.lru_cache(maxsize=256)
def _resolved(filename: str) -> Path:
    """The absolute *filename*, resolved. Kept: a claim per project file
    walks the same stack each time."""
    return Path(filename).resolve()


def _inside(filename: str, root: Path) -> bool:
    """Whether the code file *filename* lies under *root*: not one that is
    no file (``<string>``: ``python -c``, standard input, ``exec``), nor a
    relative one of a current directory that is gone."""
    if filename.startswith("<"):
        return False
    try:
        path = os.path.abspath(filename)
    except OSError:
        return False
    return under(_resolved(path), root)


def find_caller_file(root: Path = _PACKAGE_DIR) -> str | None:
    """The file of the nearest frame whose code lies outside *root* (the
    package): the code that called Pitloom. ``None`` when every frame is
    inside it, or the interpreter shows none. Compiled code that was moved
    without its source names the folder it was compiled in: that one is the
    package's too."""
    frame = inspect.currentframe()
    if frame is None:
        return None
    own = os.path.dirname(os.path.dirname(frame.f_code.co_filename))
    compiled_in = os.path.join(own, "") if own else None
    while frame is not None:
        file = frame.f_code.co_filename
        moved = compiled_in is not None and file.startswith(compiled_in)
        if not (root == _PACKAGE_DIR and moved) and not _inside(file, root):
            return file
        frame = frame.f_back
    return None


def _is_stdlib_file(path: str) -> bool:
    """Whether *path* is a file of the standard library, not of a package
    installed below it (``site-packages``, ``dist-packages``). An
    interpreter whose ``os`` has no file shows none."""
    library = getattr(os, "__file__", None)
    if library is None:
        return False
    root, file = Path(library).resolve().parent, Path(path).resolve()
    return under(file, root) and not (
        {"site-packages", "dist-packages"} & set(file.parts[len(root.parts) :])
    )


def called_by_script() -> bool:
    """Whether the code that called Pitloom is someone's: not only the
    interpreter's or the standard library's own (the import system, a
    thread's runner), nor of an interpreter that hides its frames."""
    path = find_caller_file()
    return not (path is None or path.startswith("<frozen ") or _is_stdlib_file(path))


def caller_file(root: Path = _PACKAGE_DIR) -> str:
    """:func:`find_caller_file`, where there must be one.

    Raises:
        pitloom.core.internal_error.InternalError: Every frame is inside
            *root*: no caller outside it, which a library call always has.
    """
    found = find_caller_file(root)
    if found is None:
        raise InternalError("no caller outside the package")
    return found


def caller_claim(
    field: str,
    note: str | None = None,
    *,
    asserter: cm.Asserter = cm.SBOM_AUTHOR,
    argument: str | None = None,
) -> cm.Claim:
    """The claim that a library caller states *field*: ``declared``, its
    source the calling script (kind ``caller``); *note*, the
    caller's own words on where the value is from. *asserter*: the operator
    of Pitloom, ``sbom-author``, or ``originator`` for a field where the
    caller hands on what the element's maker states. *argument*, the source's
    location: the argument that gave the value, where two give one field."""
    source = cm.SourceRef(
        label=cwd_relative_label(caller_file()),
        kind=cm.KIND_CALLER,
        location=argument,
    )
    return cm.Claim(
        field=field,
        source=source,
        asserter=asserter,
        basis=cm.DECLARED,
        note=note,
    )


def invocation_claim(field: str, argument: str) -> cm.Claim:
    """The claim that *field* is what the user gave when starting the run:
    on the command line the value of *argument*, else the library caller's
    argument (the caller is the source; no location)."""
    if current_surface() != SURFACE_CLI:
        return caller_claim(field)
    source = cm.SourceRef(label=COMMAND_LINE, kind=cm.KIND_CONFIG, location=argument)
    return cm.Claim(
        field=field, source=source, asserter=cm.SBOM_AUTHOR, basis=cm.DECLARED
    )
