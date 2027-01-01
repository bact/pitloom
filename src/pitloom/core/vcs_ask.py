# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a build backend asks Git (or Mercurial) of a scanned project, asked
without the programs that the settings of the repository found there name.

Poetry asks which files are ignored, PDM which version the tags give. A file
system monitor, a hook, the transport of a missing object or a Mercurial
extension would be the project's code, and a folder of a repository can look
like a repository of its own, with such settings. The settings are given with
each call, never set in this process, whose other threads may start Git too.

Both functions replace a name of the backend for good, once. The answers are the
same; pdm-backend's own caller, out of Pitloom's block, is asked as before.

A program that has not answered within the time limit
(:mod:`pitloom.core.timed_run`) is killed, one ``WARNING:`` names the limit
(:func:`say_unanswered`), and nothing is taken from another source in its place.

See also: :mod:`pitloom.core._models_wheel_poetry` and
:mod:`pitloom.extract.project.pdm` (which call them),
:mod:`pitloom.core._models_wheel_guard` (the stop within a Git URL's clone).
"""

from __future__ import annotations

import functools
import logging
import os
import re
import shlex
import subprocess  # nosec B404
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Final, cast

from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.discovery_limit import (
    NOT_READ,
    FileListNotReadError,
    first_in_run,
)
from pitloom.core.program_lookup import path_lookup
from pitloom.core.timed_run import run_timed, time_cap
from pitloom.logging_config import once_path
from pitloom.messages.dynamic_fields import DYNAMIC_FIELD_UNUSABLE
from pitloom.messages.files import OVER_CAP, warn_over_cap

log = logging.getLogger(__name__)

__all__ = [
    "RepositoryFilterError",
    "RepositoryTimeoutError",
    "RepositoryUnansweredError",
    "ask_for_pdm",
    "ask_for_poetry",
    "tracked_files",
    "quiet_environ",
    "say_unanswered",
]

#: Asks Git *args* in a folder: its exit status and what it says.
_Ask = Callable[[tuple[str, ...], str], tuple[int, str]]

#: The settings that name the program of a filter, or one Git LFS starts in its.
_FILTERS: Final = r"^(filter\..*\.(clean|process)|lfs\.extension\..*)$"

#: What Git LFS itself writes, in a repository's settings with ``--local``: it
#: starts no more than in the user's.
_GIT_LFS: Final = frozenset(
    {
        "filter.lfs.clean\ngit-lfs clean -- %f",
        "filter.lfs.process\ngit-lfs filter-process",
        "filter.lfs.process\ngit-lfs filter-process --skip",
    }
)

#: Whether pdm-backend asks for Pitloom, not for a program that uses both.
_FOR_PITLOOM: Final[ContextVar[bool]] = ContextVar("for_pitloom", default=False)

#: What a program that is not there answers.
_NOT_STARTED: Final = (127, "", "")

#: Git settings that no repository's own can undo.
_SETTINGS: Final = (
    # A repository without a .git is one only when named as such (Git 2.38).
    ("safe.bareRepository", "explicit"),
    ("core.fsmonitor", "false"),
    ("core.hooksPath", os.devnull),
)


class RepositoryFilterError(Exception):
    """A repository's own settings define a filter, a program that Git would
    start: it is not asked."""


class RepositoryUnansweredError(FileListNotReadError):
    """Git did not answer within the time limit, which a ``WARNING:`` said:
    the files it would leave out are not known."""


class RepositoryTimeoutError(subprocess.TimeoutExpired):
    """A program that Pitloom starts for pdm-backend ran past the time limit;
    a :class:`subprocess.TimeoutExpired` of the project's own code is not one."""

    def __init__(
        self, cmd: str | list[str], timeout: float, *, pitloom_code: str
    ) -> None:
        super().__init__(cmd, timeout)
        self.pitloom_code = pitloom_code


class _GitNotStartedError(subprocess.SubprocessError):
    """What pdm-backend says of a Git it cannot start, the detail of the
    version's line."""

    def __init__(self, detail: str, *, pitloom_code: str) -> None:
        super().__init__(detail)
        self.pitloom_code = pitloom_code


#: What pdm-backend says of a Git that Windows cannot start in a folder.
_MSYS2_GIT: Final = (
    "The above error is most likely caused by an unsupported MSYS2 git binary "
    "at {}. Please point your PATH to a different git binary such as Git For "
    "Windows."
)


def say_unanswered(folder: Path, outcome: str) -> None:
    """The one ``WARNING:`` of a run that Git or Mercurial, asked about the
    repository of *folder*, ran past the time limit, so that *outcome*."""
    if first_in_run(say_unanswered, once_path(str(folder)), outcome):
        cap = time_cap("version-control-query")
        warn_over_cap(log, cap, str(folder), outcome)


def quiet_environ(count: str = "") -> dict[str, str]:
    """Variables for a Git or Mercurial that starts no program a repository's
    settings name, nor fetches; Git's settings come after the *count* (as
    ``GIT_CONFIG_COUNT`` says it) that the environment they join gives."""
    first = int(count) if count.isascii() and count.isdigit() else 0
    env = {
        "GIT_ALLOW_PROTOCOL": "none",
        "GIT_CONFIG_COUNT": str(first + len(_SETTINGS)),
        "GIT_NO_LAZY_FETCH": "1",
        "HGRCSKIPREPO": "1",
    }
    for index, (key, value) in enumerate(_SETTINGS, start=first):
        env[f"GIT_CONFIG_KEY_{index}"] = key
        env[f"GIT_CONFIG_VALUE_{index}"] = value
    return env


class _Ignored:  # pylint: disable=too-few-public-methods
    """What poetry-core asks of a repository."""

    def __init__(self, files: list[str]) -> None:
        self._files = files

    def get_ignored_files(self) -> list[str]:
        """The untracked files that are ignored, from the repository's root."""
        return self._files


def _git(
    program: str, *args: str, cwd: Path | None = None, given: bytes = b""
) -> bytes:
    """What Git (*program*) says to *args*, *given* that input, asked in *cwd*
    (the current directory).

    Raises:
        OSError: It cannot be started.
        subprocess.CalledProcessError: It fails.
        subprocess.TimeoutExpired: It runs past the time limit.
    """
    done = run_timed(
        [program, *args],
        cwd=None if cwd is None else os.fspath(cwd),
        env={**os.environ, **quiet_environ(os.environ.get("GIT_CONFIG_COUNT", ""))},
        given=given,
    )
    return done.stdout


def _is_ignored(program: str, folder: Path) -> bool:
    try:
        _git(program, "check-ignore", ".", cwd=folder)
    except subprocess.CalledProcessError:
        return False
    return True


def _repository(directory: Path) -> _Ignored | None:
    """The repository of *directory*, as ``poetry.core.vcs.get_vcs`` finds it:
    ``None`` where Git finds none or ignores the directory, and in a Git URL's
    clone, which has no untracked file.

    Raises:
        RepositoryUnansweredError: Git ran past the time limit.
    """
    program = path_lookup("git")
    if program is None or in_remote_clone():
        return None
    folder = directory.resolve(strict=True)
    try:
        return _ignored_in(program, folder)
    except subprocess.TimeoutExpired:
        say_unanswered(folder, NOT_READ)
        cap = time_cap("version-control-query")
        raise RepositoryUnansweredError(cap.note, pitloom_code=OVER_CAP.code) from None


def _ignored_in(program: str, folder: Path) -> _Ignored | None:
    """As :func:`_repository`, of the resolved *folder*."""
    try:
        if _is_ignored(program, folder):
            return None
        up = _git(program, "rev-parse", "--show-cdup", cwd=folder)
        root = (folder / os.fsdecode(up.strip())).resolve()
    except (OSError, subprocess.CalledProcessError):
        return None
    where = ("--git-dir", (root / ".git").as_posix(), "--work-tree", root.as_posix())
    listed = _git(program, *where, "ls-files", "--others", "-i", "--exclude-standard")
    files = listed.decode("utf-8").strip()
    return _Ignored(files.split("\n") if files else [])


def ask_for_poetry() -> None:
    """Have poetry-core ask Git through this module."""
    # pylint: disable-next=import-outside-toplevel
    from poetry.core import vcs

    # Its own class answers more than it is asked here.
    vcs.get_vcs = _repository  # type: ignore[assignment]


def _parents(name: str) -> set[str]:
    """The folders that hold the file *name*."""
    parts = name.split("/")
    return {"/".join(parts[:end]) for end in range(1, len(parts))}


def _tracked(program: str, repository: Path, seen: set[str]) -> list[str]:
    """The files of the index of *repository*, and of the submodules checked
    out in it, without what ``export-ignore`` keeps out of an archive."""
    real = os.path.realpath(repository)
    if real in seen:
        return []
    seen.add(real)
    kept = ("--", ".", ":(exclude,attr:export-ignore)")
    said = _git(program, "ls-files", "--stage", "-z", *kept, cwd=repository)
    names = {
        name: about.startswith("160000 ")
        for about, _, name in (e.partition("\t") for e in os.fsdecode(said).split("\0"))
        if name
    }
    # The attribute of a folder is not one of the files in it.
    folders = {name for name, is_submodule in names.items() if is_submodule}
    folders.update(*map(_parents, names))
    asked = os.fsencode("\0".join(f"{folder}/" for folder in sorted(folders)))
    said = _git(
        program,
        *("check-attr", "-z", "--stdin", "export-ignore"),
        cwd=repository,
        given=asked,
    )
    fields = os.fsdecode(said).split("\0")
    left = {
        folder.rstrip("/")
        for folder, value in zip(fields[::3], fields[2::3], strict=False)
        if value == "set"
    }
    found: list[str] = []
    for name, is_submodule in names.items():
        if name in left or left & _parents(name):
            continue
        if not is_submodule:
            found.append(name)
        elif os.path.lexists(repository / name / ".git"):
            inner = _tracked(program, repository / name, seen)
            found.extend(f"{name}/{path}" for path in inner)
    return found


def tracked_files(folder: Path) -> list[str] | None:
    """The files under *folder*, relative to it, that Git tracks and an archive
    of the repository would hold; ``None`` where Git gives no answer (no Git,
    no repository, no commit).

    Raises:
        RepositoryUnansweredError: Git ran past the time limit.
    """
    # Imported here: it imports the messages, which import this package.
    # pylint: disable-next=import-outside-toplevel
    from pitloom.core._models_wheel_clone import clone_root

    program = path_lookup("git")
    if program is None:
        return None
    try:
        if in_remote_clone():
            top = Path(clone_root(folder))
            base = os.path.relpath(os.path.realpath(folder), top)
            prefix = "" if base == os.curdir else f"{Path(base).as_posix()}/"
        else:
            said = _git(program, "rev-parse", "--show-toplevel", cwd=folder)
            top = Path(os.fsdecode(said.rstrip(b"\r\n")))
            # Git's own spelling of the folder: that of the names it lists.
            said = _git(program, "rev-parse", "--show-prefix", cwd=folder)
            prefix = os.fsdecode(said.rstrip(b"\r\n"))
        _git(program, "rev-parse", "--verify", "HEAD", cwd=top)
        found = _tracked(program, top, set())
    except (OSError, subprocess.CalledProcessError):
        return None
    except subprocess.TimeoutExpired:
        say_unanswered(folder, NOT_READ)
        cap = time_cap("version-control-query")
        raise RepositoryUnansweredError(cap.note, pitloom_code=OVER_CAP.code) from None
    return [
        os.path.normpath(name[len(prefix) :])
        for name in found
        if name.startswith(prefix)
    ]


def _set_filter(ask: _Ask, folder: str, seen: set[str]) -> bool:
    """Whether the settings of the repository at *folder*, or of a submodule in
    it, define a filter, which Git starts on a file that looks changed. One of
    the user's or the system's own settings is none, nor is Git LFS's own. A Git
    too old to say whose a setting is (before 2.26) counts as one, as does a
    repository whose files its settings place elsewhere, submodules too."""
    real = os.path.realpath(folder)
    if real in seen:
        return False
    seen.add(real)
    asked = ("config", "-z", "--show-scope", "--get-regexp", _FILTERS)
    status, listed = ask(asked, folder)
    # 1 is Git's answer for "none".
    if status not in (0, 1):
        return True
    fields = listed.split("\0")
    for scope, setting in zip(fields[::2], fields[1::2], strict=False):
        if scope in ("local", "worktree") and setting not in _GIT_LFS:
            return True
    top = ask(("rev-parse", "--show-toplevel"), folder)[1]
    if os.path.realpath(top) != real:
        return True
    for entry in ask(("ls-files", "--stage", "-z"), folder)[1].split("\0"):
        inner = os.path.join(folder, entry.partition("\t")[2])
        is_submodule = entry.startswith("160000 ")
        if is_submodule and os.path.lexists(os.path.join(inner, ".git")):
            if _set_filter(ask, inner, seen):
                return True
    return False


@functools.lru_cache(maxsize=8)
def _skips_settings(program: str) -> bool:
    """Whether the Mercurial at *program* knows ``HGRCSKIPREPO`` (5.3), asked
    at the root of the file system, where no repository's settings are read."""
    done = run_timed(
        [program, "version", "-q"],
        cwd=Path(program).anchor,
        env={**os.environ, **quiet_environ(), "HGPLAIN": "1"},
        check=False,
    )
    found = re.search(rb"version (\d+)\.(\d+)", done.stdout)
    return found is not None and (int(found[1]), int(found[2])) >= (5, 3)


@contextmanager
def ask_for_pdm() -> Iterator[None]:
    """Within the block, have pdm-backend start Git and Mercurial with
    :func:`quiet_environ` (it takes the variables of Git, the user's settings
    too, out of the environment), from a directory of ``PATH`` alone, a
    Mercurial that heeds it and a Git where no setting of the repository starts
    a filter, else :class:`RepositoryFilterError` is raised in it. One that
    runs past the time limit raises :class:`RepositoryTimeoutError` in it.

    Raises:
        AttributeError: This version starts them another way.
    """
    # pylint: disable-next=import-outside-toplevel
    from pdm.backend.hooks.version import scm

    # No public name: pdm-backend has no other place to give them.
    # pylint: disable-next=protected-access
    start: Any = scm._subprocess_call
    if getattr(start, "__module__", None) != __name__:
        # pylint: disable-next=protected-access
        scm._subprocess_call = _as_pitloom_asks(start)
    token = _FOR_PITLOOM.set(True)
    try:
        yield
    finally:
        _FOR_PITLOOM.reset(token)


def _timed_call(
    cmd: list[str],
    cwd: str | os.PathLike[str] | None,
    extra_env: dict[str, str],
) -> tuple[int, str, str]:
    """What pdm-backend's ``_subprocess_call`` does, within the time limit:
    the user's Git variables are left out but for those that name programs, and
    the answers are stripped text."""
    kept = ("GIT_EXEC_PATH", "GIT_SSH", "GIT_SSH_COMMAND")
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_") or key in kept
    }
    # An isolated build's own entries can break a program written in Python.
    if "PYTHONPATH" in env:
        entries = env["PYTHONPATH"].split(os.pathsep)
        env["PYTHONPATH"] = os.pathsep.join(
            entry for entry in entries if "-build-env-" not in entry
        )
    env.update({"LC_ALL": "C", "LANG": "", "HGPLAIN": "1", **extra_env})
    done = run_timed(
        cmd, cwd=None if cwd is None else os.fspath(cwd), env=env, check=False
    )
    out, err = (
        said.decode("utf-8", "surrogateescape").strip()
        for said in (done.stdout, done.stderr)
    )
    return done.returncode, out, err


def _words(cmd: str | list[str]) -> list[str]:
    return shlex.split(cmd) if isinstance(cmd, str) else cmd


def _ask_within_block(
    cmd: str | list[str],
    cwd: str | os.PathLike[str] | None,
    extra_env: dict[str, str] | None,
) -> tuple[int, str, str]:
    """What :func:`ask_for_pdm` says of a program in its block."""
    words = _words(cmd)
    name = Path(words[0]).stem.lower()
    program = path_lookup(name)
    if program is None or (name == "hg" and not _skips_settings(program)):
        return _NOT_STARTED

    def ask(args: tuple[str, ...], folder: str) -> tuple[int, str]:
        status, said, _ = _timed_call([program, *args], folder, quiet_environ())
        return status, said

    # The one question that names no file.
    if name == "git" and words[1] != "rev-parse":
        if _set_filter(ask, os.fspath(cwd or "."), set()):
            raise RepositoryFilterError
    environ = {**(extra_env or {}), **quiet_environ()}
    return _timed_call([program, *words[1:]], cwd, environ)


def _as_pitloom_asks(start: Any) -> Any:
    """pdm-backend's *start*, of a program, with what :func:`ask_for_pdm` says
    in its block; as it is out of one."""

    def _subprocess_call(
        cmd: str | list[str],
        cwd: str | os.PathLike[str] | None = None,
        extra_env: dict[str, str] | None = None,
    ) -> tuple[int, str, str]:
        if not _FOR_PITLOOM.get():
            return cast("tuple[int, str, str]", start(cmd, cwd, extra_env))
        try:
            return _ask_within_block(cmd, cwd, extra_env)
        except subprocess.TimeoutExpired as exc:
            raise RepositoryTimeoutError(
                exc.cmd, exc.timeout, pitloom_code=OVER_CAP.code
            ) from None
        except NotADirectoryError as exc:
            if getattr(exc, "winerror", None) != 267:
                raise
            raise _GitNotStartedError(
                _MSYS2_GIT.format(_words(cmd)[0]),
                pitloom_code=DYNAMIC_FIELD_UNUSABLE.code,
            ) from exc

    return _subprocess_call
