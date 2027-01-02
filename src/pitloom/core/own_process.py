# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Call a function of Pitloom's in a process of its own, killed when it takes
too long with all it started: a pattern match, once begun, ends only with its
process.

Unless the project's code runs there, it may hold
:data:`MEMORY_BYTES` of memory; past that it is ended
(:mod:`pitloom.core.process_memory`).

The process is started by the interpreter that runs Pitloom, isolated (no
``PYTHON*`` variable, user site or current directory), with the import path
the caller gives. It works for this process: what it logs is said here, and
what is said once per process stays so. Its temporary directory is made and
removed here, as a killed process removes nothing, unless the caller leaves it
this process's (``own_temp=False``): the project's code may answer with files
it wrote there, which are read after the process ended.

On the command line a termination signal stops it first
(:class:`~pitloom.core.build_signals.TerminationGuard`). The library and the
Hatchling hook install no signal handler for it; when they are ended by one,
it ends itself a little after the limit
(:data:`~pitloom.core._own_process_child.GRACE_SECONDS`).

See also: :mod:`pitloom.core._own_process_child` (what runs there),
:mod:`pitloom.core.bounded_run` (the kill, on each system),
:mod:`pitloom.core._discovery_run` and
:mod:`pitloom.extract.project._license_files_check` (who calls).
"""

from __future__ import annotations

import functools
import json
import locale
import logging
import os
import subprocess  # nosec B404
import sys
import tempfile
import threading
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import IO, Any, Final

from pitloom.core import bounded_run
from pitloom.core._own_process_child import READY, Answer, Asked, Clone
from pitloom.core._own_process_records import log_levels, say_again
from pitloom.core._stderr_relay import pass_on, relay_captured_stderr
from pitloom.core.build_signals import FILE_LIST_ACTIVITY, TerminationGuard
from pitloom.core.clone_mark import (
    in_remote_clone,
    remote_clone_root,
    remote_clone_trusted,
    remote_clone_url,
)
from pitloom.core.internal_error import InternalError, reraise_internal
from pitloom.core.process_memory import held_bytes
from pitloom.core.temp_dirs import KILLED_TREE_PATIENCE_SECONDS, remove_temp_dir
from pitloom.logging_config import mark_said_once, said_once
from pitloom.messages import FILE_LIST_FRAME, SURFACE_CLI, current_surface

__all__ = [
    "MEMORY_BYTES",
    "ProcessEndedError",
    "NotStartedError",
    "TooLongError",
    "call_in_own_process",
]

log = logging.getLogger(__name__)

#: Reads what is asked with the import path of the asking process, before
#: anything is imported from it. Unless the project's code runs there, or the
#: package was imported as the interpreter started (a ``.pth`` file), it is put
#: in place first without its ``__init__`` run
#: (:mod:`pitloom.core._package_on_first_use`).
_BOOT: Final = """\
import importlib.util, json, sys
asked = json.loads(sys.stdin.buffer.readline())
sys.path[:] = asked["path"]
light = not asked["runs_project_code"] and "pitloom" not in sys.modules
if light:
    spec = importlib.util.find_spec("pitloom")
    sys.modules["pitloom"] = importlib.util.module_from_spec(spec)
from pitloom.core._own_process_child import main
main(asked, light=light)
"""

#: The most bytes of memory the process may hold where no code of the project's
#: runs: what an ordinary list of some hundred thousand files needs, many times.
MEMORY_BYTES: Final = 2 << 30
#: The most bytes of an answer: some millions of files.
_MAX_ANSWER_BYTES: Final = 1 << 30
#: The last bytes kept of a standard error that is not passed on.
_STDERR_BYTES: Final = 64 * 1024
#: The variables that name the directory of temporary files.
_TEMP_VARIABLES: Final = ("TMPDIR", "TEMP", "TMP")


class NotStartedError(Exception):
    """The process did not start, or runs no Pitloom; nothing was called."""


class ProcessEndedError(Exception):
    """The process ended without an answer (the system killed it, a fault in a
    library ended it, or it held too much memory), or with one that is too
    large."""


class TooLongError(Exception):
    """The limit passed. *stopped*: whether the process is gone, or is still
    there as the system refused the kill."""

    def __init__(self, *, stopped: bool) -> None:
        super().__init__("stopped at its time limit")
        self.stopped = stopped


def call_in_own_process(
    function: str,
    argument: Mapping[str, Any],
    seconds: float,
    *,
    path: list[str],
    runs_project_code: bool = False,
    own_temp: bool = True,
) -> Any:
    """What *function* (``module:function``, importable with *path*) returns
    for *argument*, both JSON, called in a process of its own for at most
    *seconds*; its log records are said here first.

    *runs_project_code*: the project's code runs there. What it writes to the
    standard error is written to this process's as it comes, whole, as when it
    runs here, and the whole package is imported first, as the code may use it.
    Else only what *function* needs of Pitloom is imported, and the standard
    error is the interpreter's own or a library's, logged at ``DEBUG``.
    *own_temp*: it has a temporary directory of its own, removed with it.
    *seconds* may be ``math.inf``. Its memory has no limit where the project's
    code runs, as a library that code imports may need any amount.

    Raises:
        NotStartedError: There is no such process, whatever the reason.
        TooLongError: It was killed at the limit, or *seconds* leave no time.
        ProcessEndedError: It ended without an answer.
        pitloom.core.internal_error.InternalError: *function* raised one.
    """
    if seconds <= 0:
        raise TooLongError(stopped=True)
    # The directory that holds Pitloom last, however it is on the path here.
    asked = Asked(
        runs_project_code=runs_project_code,
        path=[
            *(entry for entry in path if isinstance(entry, str)),
            str(Path(__file__).resolve().parents[2]),
        ],
        function=function,
        argument=argument,
        clone=_clone(),
        said=sorted(said_once()),
        surface=current_surface(),
        levels=log_levels(),
        seconds=seconds,
        memory_limit=None if runs_project_code else MEMORY_BYTES,
    )
    relay = functools.partial(pass_on, to=sys.stderr) if runs_project_code else None
    line = json.dumps(asked).encode("ascii") + b"\n"
    done = _run(line, asked, own_temp, relay)
    stdout = done.stdout
    if done.status is None:
        raise TooLongError(stopped=True)
    if stdout is not None and not stdout.startswith(READY):
        raise NotStartedError(f"it ended with status {done.status}")
    relay_captured_stderr(
        done.stderr.decode("utf-8", "replace"),
        done.stderr_dropped,
        lambda line: log.debug("own process: %s", line),
        lambda count: log.debug("own process: %d bytes not shown", count),
    )
    if stdout is None:
        raise ProcessEndedError("its answer is too large")
    if done.status != 0:
        raise ProcessEndedError(f"its process ended with status {done.status}")
    answer: Answer = json.loads(stdout[len(READY) :])
    say_again(answer["records"])
    mark_said_once((name, key) for name, key in answer["said"])
    if answer["internal"] is not None:
        raise InternalError(answer["internal"])
    return answer["value"]


def _clone() -> Clone | None:
    """The clone that is read here, if any."""
    if not in_remote_clone():
        return None
    return Clone(
        root=remote_clone_root(),
        trusted=remote_clone_trusted(),
        url=remote_clone_url(),
    )


def _command() -> list[str]:
    """The command of the process: this interpreter, isolated, with the
    options of this one that an isolated one would not have.

    Raises:
        NotStartedError: This program is no Python interpreter to start again.
    """
    if not sys.executable or getattr(sys, "frozen", False):
        raise NotStartedError("no Python interpreter to start")
    command = [sys.executable, "-I"]
    if sys.flags.dont_write_bytecode:
        command.append("-B")
    if sys.flags.optimize:
        command.append("-" + "O" * sys.flags.optimize)
    if sys.pycache_prefix is not None:
        command += ["-X", f"pycache_prefix={sys.pycache_prefix}"]
    # Always: without it, the C locale turns the mode on there.
    command += ["-X", f"utf8={sys.flags.utf8_mode}"]
    for option in sys.warnoptions:
        command += ["-W", option]
    return [*command, "-c", _BOOT]


def _keeps_c_locale() -> bool:
    """Whether this process reads a file name in the C locale, which it kept.
    None does on Windows, where file names are Unicode."""
    return os.name == "posix" and locale.setlocale(locale.LC_CTYPE) == "C"


@contextmanager
def _environment(own_temp: bool) -> Iterator[dict[str, str]]:
    """The environment of the process: this one's, and with *own_temp* a
    temporary directory of its own, removed at the end of the block; without
    one when none can be made (what needs one then says so)."""
    env = dict(os.environ)
    if _keeps_c_locale() and not env.get("LC_ALL"):
        # An isolated process would leave it, and read a file name as another
        # text.
        env["LC_ALL"] = "C"
    if not own_temp:
        yield env
        return
    try:
        own = tempfile.mkdtemp(prefix="pitloom-files-")
    except OSError:
        yield env
        return
    try:
        yield {**env, **dict.fromkeys(_TEMP_VARIABLES, own)}
    finally:
        remove_temp_dir(
            own, frame=FILE_LIST_FRAME, patience=KILLED_TREE_PATIENCE_SECONDS
        )


@contextmanager
def _signals() -> Iterator[Callable[[], None] | None]:
    """On the command line, what raises once a termination signal came, which
    then ends this process at the end of the block; else ``None``."""
    if current_surface() != SURFACE_CLI:
        yield None
        return
    with TerminationGuard() as termination, termination.hold(FILE_LIST_ACTIVITY):
        yield termination.raise_if_pending


def _feed(proc: subprocess.Popen[bytes], asked: bytes) -> None:
    """Give *proc* what is *asked*, from a thread: a program that reads none of
    it holds no write of this one."""
    pipe, proc.stdin = proc.stdin, None  # that thread closes it
    if pipe is None:
        return

    def write() -> None:
        with suppress(OSError):  # it ended before it read
            pipe.write(asked)
        with suppress(OSError):
            pipe.close()

    threading.Thread(target=write, daemon=True).start()


def _watch(
    pid: int, limit: int | None, signalled: Callable[[], None] | None
) -> Callable[[], None] | None:
    """What is called at each look at the process *pid*: *signalled*, if any,
    then what raises :class:`ProcessEndedError` once it holds over *limit*."""
    if limit is None:
        return signalled

    def look() -> None:
        if signalled is not None:
            signalled()
        if (held_bytes(pid) or 0) > limit:
            raise ProcessEndedError(
                f"its process held more than {limit / (1 << 30):g} GiB of memory"
            )

    return look


def _run(
    line: bytes,
    asked: Asked,
    own_temp: bool,
    relay: Callable[[IO[bytes]], None] | None,
) -> bounded_run.Captured:
    """Start the process, give it *line*, which is *asked*, and wait for its end
    or a limit; *relay*, if any, reads its standard error.

    Raises:
        ProcessEndedError: It was killed, as it held too much memory.
        NotStartedError: The system did not start it, or no thread to ask it.
        TooLongError: It was killed, and is still there.
    """
    command = _command()
    with _signals() as signalled, _environment(own_temp) as env:
        try:
            proc = bounded_run.start(command, env=env, stdin=subprocess.PIPE)
        except OSError as exc:
            raise NotStartedError(exc.strerror or type(exc).__name__) from exc
        except (RuntimeError, TypeError, ValueError) as exc:
            reraise_internal(exc)
            raise NotStartedError(str(exc)) from exc
        try:
            _feed(proc, line)
            return bounded_run.capture_started(
                proc,
                asked["seconds"],
                stdout_limit=_MAX_ANSWER_BYTES,
                stderr_limit=_STDERR_BYTES,
                stderr_keep="tail",
                stderr_to=relay,
                watch=_watch(proc.pid, asked["memory_limit"], signalled),
            )
        except bounded_run.NotStopped:
            raise TooLongError(stopped=False) from None
        except RuntimeError as exc:  # no thread left to start
            reraise_internal(exc)
            raise NotStartedError(str(exc)) from exc
        finally:
            bounded_run.stop(proc)
