# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a file discovery runs within: the project directory as the working
directory for a backend that resolves paths from it
(:func:`discovery_chdir`), and, in a Git URL's clone, a wall-clock cap and a
stop before any module of the clone runs (:func:`discovery_deadline`).

Unless the project's code may run, the import path does not hold the working
directory (``''``, ``'.'``, a relative entry: a library caller's ``python -c``,
a REPL, a notebook) while that is the project's: a module setuptools or a
plugin imports lazily (``Cython``, ``dl``), or an entry point a
``*.dist-info`` of the project declares, would be the project's code. In a
clone it does not hold the clone by its full path either; a local project that
the user put there (``PYTHONPATH``, an editable install) stays.

A discovery has a process of its own, which is killed at the time limit
(:mod:`pitloom.core._discovery_run`); there this cap is off, and the stop
before a module stays. Where there is no such process, and for a PDM
version, the cap is checked cooperatively, at each function call of the
discovering thread (a profile hook of that thread alone, so a call blocked
in C is not stopped): past the limit it raises :class:`_Expired`, which
leaves the discovery as
:class:`~pitloom.core.discovery_limit.DiscoveryTimeoutError` after one
``over-cap`` ``WARNING:``. Two folder
links to ``.`` would make a walk endless; a clone drops every folder link
(:func:`pitloom.extract.remote.git.fetch_git_project`), so the cap is the
second guard. (An exception raised into the thread from a timer, with
``PyThreadState_SetAsyncExc``, escapes ``try`` blocks on Python 3.13.)

The same hook sees each module that starts: one of the clone's, whatever
setting of a backend named it, is stopped before its first statement
(:class:`_CloneCode`), and the discovery fails; so is a version control program
that a backend or its plugin starts, unless it is Git at the clone's root. So
what leaves the settings that name code out
(:mod:`pitloom.core._models_wheel_clone`) need not read each as the backend does.
It is a second guard, behind the settings left out: it does not see every way to
start code.

The stop is one shot: Python removes a profile hook that raises. So does
an error of its own (a ``RecursionError``, a path with a NUL). So an audit hook,
which Python keeps, refuses this thread a module or a program while the profile
hook of its block is gone (:func:`_refuse_unwatched`), and the block fails though
what was raised was swallowed. A call
made by a finaliser (a generator closed when ``any()`` cuts it short, as
setuptools' package filter does) cannot raise: the stop would be "ignored"
and the block left without a cap. So the hook never stops at a ``call``
event of a generator, coroutine or asynchronous generator frame (a start, a
resume, or a close by a finaliser); a ``c_call`` still stops, so a walk in
``os.walk`` is capped at its next C call. Limits: a finaliser that calls
past the cap still swallows the stop (a ``__del__`` method, a weakref
callback, or generator cleanup that makes a call, in ``try/finally`` or
``except GeneratorExit``, when the generator is dropped past the cap); and
a loop of generator frames alone, with no C call and no plain Python call
inside, is not stopped until the first call after it.

See also: :mod:`pitloom.core._models_wheel_setuptools` and
:mod:`pitloom.core._models_wheel_pdm` (the backends that chdir),
:mod:`pitloom.core._models_wheel_clone` (what a clone leaves out).
"""

from __future__ import annotations

import _imp
import gc
import importlib
import inspect
import logging
import os
import subprocess  # nosec B404
import sys
import threading
import time
import warnings
from collections.abc import Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager, nullcontext
from functools import cache
from pathlib import Path, PurePath
from traceback import clear_frames
from types import CodeType, FrameType, TracebackType
from typing import Any, Final, NoReturn

from pitloom.core._models_wheel_clone import clone_root
from pitloom.core._models_wheel_types import CloneCodeRefusedError, DiscoveryExitError
from pitloom.core._project_code import ProjectCode
from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.current_dir import current_dir
from pitloom.core.discovery_limit import (
    NOT_READ,
    DiscoveryTimeoutError,
    say_over_limit,
    spent,
    time_allowed,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_confine import is_inside
from pitloom.messages.files import OVER_CAP

log = logging.getLogger(__name__)


class _Expired(BaseException):
    """Raised in the discovering thread when the time limit has
    passed: a ``BaseException``, so no ``except Exception`` of a backend
    swallows it."""


class _CloneCode(BaseException):
    """Raised in the discovering thread when a module of the clone is about to
    run, or a program that takes its settings from the clone: a
    ``BaseException``, as :class:`_Expired` is."""


@contextmanager
def discovery_chdir(project_dir: Path, *, code: ProjectCode) -> Iterator[None]:
    """Run the block from *project_dir* as the working directory (a
    process-wide ``os.chdir()``, safe only under the discovery dispatcher's
    exclusive write lock), restored on exit; unless the project's
    *code* runs, with the working directory, and a clone, off
    the import path (:func:`off_import_path`)."""
    original_cwd = current_dir()  # coded when gone, as there is no way back
    os.chdir(project_dir)
    try:
        with nullcontext() if code.runs else off_import_path(project_dir):
            with exits_fail():
                yield
    finally:
        os.chdir(original_cwd)


@contextmanager
def off_import_path(project_dir: Path) -> Iterator[None]:
    """``sys.path`` as :func:`import_path_without` gives it, restored on exit;
    the import system's caches are dropped on entry and on exit."""
    saved = list(sys.path)
    sys.path[:] = import_path_without(project_dir)
    importlib.invalidate_caches()
    try:
        yield
    finally:
        sys.path[:] = saved
        importlib.invalidate_caches()


def import_path_without(
    project_dir: Path, *, code: ProjectCode = ProjectCode.LEFT_OUT
) -> list[str]:
    """``sys.path`` without its relative entries (``''`` and ``'.'``
    included) and, in a clone, those in that of *project_dir*; its strings as
    they are if the project's *code* runs."""
    if code.runs:
        return [entry for entry in sys.path if isinstance(entry, str)]
    root = clone_root(project_dir) if in_remote_clone() else None
    return [os.fspath(entry) for entry in sys.path if _kept_entry(entry, root)]


@contextmanager
def exits_fail() -> Iterator[None]:
    """A ``sys.exit()`` in it (of the project's code, or of a backend) fails
    the discovery, not the run.

    Raises:
        pitloom.core._models_wheel_types.DiscoveryExitError: For a
            :class:`SystemExit`.
    """
    try:
        yield
    except SystemExit as exc:
        raise DiscoveryExitError(exc.code) from exc


def relative_import_path() -> bool:
    """Whether ``sys.path`` has an entry that is no absolute path."""
    return not all(_kept_entry(entry, None) for entry in sys.path)


def _kept_entry(entry: object, root: PurePath | None) -> bool:
    """Whether the ``sys.path`` *entry* is an absolute path, out of the clone
    at *root* if one is given."""
    if not isinstance(entry, (str, os.PathLike)):
        return False
    path = os.fspath(entry)
    # A NUL is checked first: Windows' realpath does not raise for one.
    if not isinstance(path, str) or "\0" in path or not os.path.isabs(path):
        return False
    if root is None:
        return True
    try:
        return not is_inside(PurePath(os.path.realpath(path)), root)
    except (OSError, ValueError) as exc:  # a NUL, or a link loop on Windows
        reraise_internal(exc)
        return False


def discovery_deadline(
    project_dir: Path, outcome: str = NOT_READ
) -> AbstractContextManager[None]:
    """In a Git URL's clone, a block stopped past the time limit
    (:func:`~pitloom.core.discovery_limit.time_allowed`)
    with one ``over-cap`` ``WARNING:`` naming *project_dir* and the *outcome*, and
    :class:`~pitloom.core.discovery_limit.DiscoveryTimeoutError`, or before a
    module of the clone runs, with
    :class:`~pitloom.core._models_wheel_types.CloneCodeRefusedError`
    (:class:`_Deadline`); out of a clone, or while a profiler watches the
    thread (its hook is left in place), no cap."""
    if not in_remote_clone() or sys.getprofile() is not None:
        return nullcontext()
    return _Deadline(project_dir, outcome)


#: ``deadline``: the :class:`_Deadline` of the block that this thread is in.
_ACTIVE: Final = threading.local()
#: The audit events of a module, an extension module and a program that start.
_STARTS: Final = frozenset(
    {
        "ctypes.dlopen",
        "exec",
        "import",
        "os.exec",
        "os.fork",
        "os.forkpty",
        "os.posix_spawn",
        "os.spawn",
        "os.startfile",
        "os.system",
        "subprocess.Popen",
    }
)


def _refuse_unwatched(event: str, _args: object) -> None:
    """The audit hook that stops what starts in a block whose profile hook is
    gone: Python removed it as it raised, and what called went on."""
    if event not in _STARTS:
        return
    deadline = getattr(_ACTIVE, "deadline", None)
    if deadline is not None and not deadline.is_watching():
        raise _CloneCode


@cache
def _add_audit_hook() -> None:
    """Install :func:`_refuse_unwatched`, once: Python cannot remove it."""
    sys.addaudithook(_refuse_unwatched)


class _Deadline:
    """A cap on the wall-clock time of the block, checked cooperatively by a
    profile hook of this thread (``sys.setprofile``) at each function call:
    past it, :class:`_Expired` is raised in the block, once (the hook is
    then off), and leaves it as
    :class:`~pitloom.core.discovery_limit.DiscoveryTimeoutError`. The
    hook never raises in :meth:`__exit__`, so the block's end is never cut
    short."""

    def __init__(self, project_dir: Path, outcome: str) -> None:
        self._project_dir = project_dir
        self._outcome = outcome
        self._root = clone_root(project_dir)
        self._started = 0.0
        self._until = 0.0
        self._seconds = 0.0
        #: What a refusal says, once there is one.
        self._refused: str | None = None
        self._expired = False
        self._outer: _Deadline | None = None

    def __enter__(self) -> None:
        _add_audit_hook()
        self._outer = getattr(_ACTIVE, "deadline", None)
        allowed = time_allowed()
        self._seconds = allowed.limit
        self._started = time.monotonic()
        self._until = self._started + allowed.seconds
        try:
            sys.setprofile(self._check)
            _ACTIVE.deadline = self
        except BaseException:  # Ctrl-C: no __exit__ follows.
            sys.setprofile(None)
            _ACTIVE.deadline = self._outer
            raise

    def is_watching(self) -> bool:
        """Whether the profile hook is still in place."""
        # A bound method is a new object each time, so it is compared by value.
        # pylint: disable-next=comparison-with-callable
        return sys.getprofile() == self._check

    def _check(self, frame: FrameType, event: str, arg: object) -> None:
        if event == "call":
            code = frame.f_code
            if code.co_name == "<module>":
                self._refuse_module(code, frame.f_globals)
            elif code is _POPEN_CODE:
                self._refuse_program(frame.f_locals)
            elif code is _EXIT_CODE or code.co_flags & _RESUMABLE:
                return
        elif event == "c_call":
            if arg is exec or arg is _create_dynamic:
                self._refuse_loaded(frame.f_locals.get("args"))
        else:
            return
        if time.monotonic() > self._until and frame.f_code is not _EXIT_CODE:
            self._expired = True
            raise _Expired

    def _refuse(self, refused: str) -> NoReturn:
        """Stop at code of the clone."""
        self._refused = refused
        raise _CloneCode

    def _refuse_module(self, code: CodeType, names: Mapping[str, Any]) -> None:
        """Stop the module that runs *code* in the namespace *names*, if of the
        clone: by the code and by the import system (a compiled file says of
        its source, and of its name, what it likes)."""
        if self._in_clone(code.co_filename) or self._in_clone(names.get("__file__")):
            self._refuse(_MODULE_NOT_RUN)

    def _refuse_loaded(self, args: object) -> None:
        """Stop what the import system runs with *args*, those of its
        ``_call_with_frames_removed``: a module's code and namespace, or the
        spec of an extension module. Another caller has no such *args*."""
        if not isinstance(args, tuple) or not args:
            return
        if isinstance(args[0], CodeType):
            self._refuse_module(args[0], args[1] if len(args) > 1 else {})
        elif self._in_clone(getattr(args[0], "origin", None)):
            self._refuse(_MODULE_NOT_RUN)

    def _refuse_program(self, given: Mapping[str, Any]) -> None:
        """Stop a version control program, started with the arguments *given*
        of :class:`subprocess.Popen`, that would take its settings, which can
        name a program, from the clone: only Git at its root takes those that
        Pitloom's own clone wrote."""
        args = given["args"]
        name = args[0] if isinstance(args, (list, tuple)) and args else args
        if not isinstance(name, (str, bytes, os.PathLike)):
            return
        words = os.path.basename(os.fsdecode(name)).lower().split() or [""]
        tool = words[0].removesuffix(".exe")
        folder = os.path.realpath(os.fsdecode(given["cwd"] or os.curdir))
        if tool == "git" and PurePath(folder) == self._root:
            return
        if tool in _VCS_PROGRAMS and self._in_clone(folder):
            self._refuse(f"{tool} is not started in the downloaded repository")

    def _in_clone(self, path: object) -> bool:
        """Whether *path* is, links followed, in the clone; one that cannot be
        resolved is taken to be. A relative one is if there is such a file: a
        module of no file may be named anything (``<string>``)."""
        if not isinstance(path, str) or not path:
            return False
        if "\0" in path:  # Windows' realpath does not raise for one.
            return os.path.isabs(path)
        try:
            if not os.path.isabs(path) and not os.path.lexists(path):
                return False
            return is_inside(PurePath(os.path.realpath(path)), self._root)
        except (OSError, ValueError) as exc:
            reraise_internal(exc)
            return True

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Remove the hook; say a cap passed, and raise for it, or for a
        module of the clone.

        Raises:
            pitloom.core.discovery_limit.DiscoveryTimeoutError: The cap
                passed.
            pitloom.core._models_wheel_types.CloneCodeRefusedError: A module
                of the clone was about to run.
        """
        # No call of Python code before the hook is off: past the cap it raises.
        try:
            # pylint: disable-next=comparison-with-callable
            watched = sys.getprofile() == self._check
            _ACTIVE.deadline = self._outer
        finally:
            sys.setprofile(None)
        spent(time.monotonic() - self._started)
        if self._refused is not None:
            raise CloneCodeRefusedError(self._refused) from None
        if not self._expired:
            if exc is None and not watched:
                raise CloneCodeRefusedError(_CHECK_LOST)
            if isinstance(exc, _CloneCode):
                raise CloneCodeRefusedError(_CHECK_LOST) from None
        else:
            # What the stopped walk held open (a scandir iterator) is let go
            # here, quietly, not when the error is dropped or collected.
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", ResourceWarning)
                clear_frames(traceback)
                if exc is not None:
                    exc.__traceback__ = None
                gc.collect()
            say_over_limit(log, self._project_dir, self._seconds, self._outcome)
            raise DiscoveryTimeoutError(
                self._seconds, pitloom_code=OVER_CAP.code
            ) from None


#: What a clone's module is refused with.
_MODULE_NOT_RUN: Final = "a module of the downloaded repository is not run"
#: What a block fails with whose profile hook an error ended.
_CHECK_LOST: Final = "the check that runs no code of the downloaded repository ended"
#: Programs that take settings, which can name a program, from the directory.
_VCS_PROGRAMS: Final = frozenset({"git", "hg", "bzr", "brz", "jj", "svn"})
#: What starts a program, and what loads an extension module.
_POPEN_CODE: Final = subprocess.Popen.__init__.__code__
_create_dynamic: Final[object] = getattr(_imp, "create_dynamic", None)
#: Code whose ``call`` event may be a close by a finaliser (see the module
#: docstring): a generator, coroutine or asynchronous generator.
# inspect defines the CO_* flags in a loop, which pylint cannot see.
# pylint: disable-next=no-member
_RESUMABLE = inspect.CO_GENERATOR | inspect.CO_COROUTINE | inspect.CO_ASYNC_GENERATOR
#: The code of :meth:`_Deadline.__exit__`, which the hook never stops.
_EXIT_CODE = _Deadline.__exit__.__code__
