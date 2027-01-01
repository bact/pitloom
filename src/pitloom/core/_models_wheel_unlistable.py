# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Warn about project directories that file discovery could not list.

Every backend's discovery delegates its directory walk to the backend's
own library: Hatchling's ``safe_walk()`` and flit-core's, pdm-backend's
and setuptools' ``os.walk()``, plus ``glob``/``Path.glob()`` (pdm-backend,
poetry-core, setuptools). None of them takes an ``onerror``, and ``glob``
swallows ``OSError`` itself, so a directory that cannot be listed drops
its whole subtree with nothing said.

:func:`warn_unlistable_dirs` records, through a PEP 578 audit hook, every
directory the block asks ``os.scandir()``/``os.listdir()`` to list in the
current context. When the block ends, each recorded directory under the
project is opened again, and one ``WARNING:`` is logged for each that
fails for a reason other than absence (per
:func:`~pitloom.core.path_probe.is_missing_errno`), ``dir-unlistable``,
the directory's name as it is on disk, escaped. The warning names only
directories the backend tried to list. Every backend can list a directory
before it applies an exclusion, so an excluded one can still be named even
though no file under it would have been included. The wording therefore
says only that the listing failed, not that files are missing; the package
keeps its hash only where the backend is known to exclude the directory
(:attr:`~pitloom.core.unseen_payload.UnseenPayload.excludes`: Hatchling).

A path the project's settings name is asked for with ``os.path.isdir()``,
which answers ``False`` for one the system refuses: nothing is listed, so
the hook sees nothing. A backend that asks so gives those paths to
:func:`note_refused`, which records the directory that refused.

The hook is installed once per process on first use and cannot be
removed. Outside the block it returns after one set-membership test and
one context-variable lookup.

A real build (``--allow-build``) walks in a child process the hook
cannot see. A listing in a process of its own
(:mod:`pitloom.core._discovery_child`) has the hook there, and tells which
directories were refused (:func:`refused_listings`).

See also: :mod:`pitloom.core._models_wheel` (the caller),
:mod:`pitloom.core.path_probe` (shared classification) and
:func:`pitloom.messages.file_discovery.warn_dir_unlistable` (the wording).
"""

from __future__ import annotations

import itertools
import logging
import os
import sys
import threading
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path, PurePath

from pitloom.core.file_identity import FileId, file_id
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_below import on_disk_parts
from pitloom.core.path_probe import is_missing_errno, stat_if_present
from pitloom.core.unseen_payload import UnseenPayload
from pitloom.messages.file_discovery import (
    warn_dir_unlistable,
    warn_payload_dir_unlistable,
)
from pitloom.messages.files import DISCOVERY_USE

__all__ = [
    "is_said_unlistable",
    "note_listed",
    "note_refused",
    "noted_listings",
    "noting_listings",
    "refused_listings",
    "warn_unlistable_dirs",
]

log = logging.getLogger(__name__)

_LISTING_EVENTS = frozenset({"os.scandir", "os.listdir"})
_ATTEMPTED: ContextVar[set[str] | None] = ContextVar(
    "pitloom_attempted_listings", default=None
)
_INSTALL_LOCK = threading.Lock()
_hook_installed = False  # pylint: disable=invalid-name


# Not measurable by coverage: CPython runs audit hooks untraced.
def _audit(event: str, args: tuple[object, ...]) -> None:  # pragma: no cover
    """Record the directory a listing call is about to open."""
    if event not in _LISTING_EVENTS:
        return
    attempted = _ATTEMPTED.get()
    if attempted is None:
        return
    # Never raise: an exception here would fail the audited call itself.
    # A file descriptor (os.fwalk) has no path to name: fsdecode() raises.
    try:
        target = args[0] if args else None
        name = "." if target is None else os.fsdecode(target)  # type: ignore[arg-type]
        # abspath() resolves a relative name against the cwd now, while a
        # chdir()ing backend (setuptools, pdm) is still inside project_dir.
        attempted.add(os.path.abspath(name))
    # pylint: disable-next=broad-exception-caught
    except Exception:  # nosec B110
        pass


def _install_hook() -> None:
    global _hook_installed  # pylint: disable=global-statement
    with _INSTALL_LOCK:
        if not _hook_installed:
            sys.addaudithook(_audit)
            _hook_installed = True


def _refuses_listing(directory: PurePath) -> bool:
    """Whether the system refuses to list *directory*, present or not."""
    try:
        with os.scandir(directory):
            return False
    except OSError as exc:  # one that is no directory is as one missing
        return not is_missing_errno(exc)


def note_refused(paths: Iterable[str], project_dir: Path) -> OSError | None:
    """Record, for :func:`warn_unlistable_dirs` to say, the directory that
    keeps the system from looking at each of *paths* (absolute): the
    outermost one of the path below *project_dir* that cannot be listed. A
    path that can be looked at, or is not there, records nothing. The first
    refusal, if any."""
    attempted = _ATTEMPTED.get()
    first: OSError | None = None
    if attempted is None:
        return None
    for path in paths:
        try:
            stat_if_present(path)
        except OSError as exc:
            first = first or exc
            chain = [PurePath(path), *PurePath(path).parents]
            inside = [one for one in chain if one.is_relative_to(project_dir)]
            refused = filter(_refuses_listing, reversed(inside))
            attempted.update(str(one) for one in itertools.islice(refused, 1))
    return first


_DirId = FileId


def _dir_id(path: PurePath, cache: dict[PurePath, _DirId | None]) -> _DirId | None:
    """:func:`~pitloom.core.file_identity.file_id` of *path*, cached."""
    if path not in cache:
        cache[path] = file_id(path)
    return cache[path]


def _project_relative(
    path: str, project_dir: Path, cache: dict[PurePath, _DirId | None]
) -> str | None:
    """*path* relative to *project_dir* in POSIX form, or ``None`` outside.

    Textual first. Failing that, by directory identity: a chdir()ing
    backend's paths come from ``os.getcwd()``, which gives the on-disk
    spelling (letter case on macOS and Windows), not *project_dir*'s.
    """
    candidate = PurePath(path)
    try:
        return candidate.relative_to(project_dir).as_posix()
    except ValueError as exc:
        reraise_internal(exc)
    root_id = _dir_id(PurePath(project_dir), cache)
    if root_id is None:
        return None
    for ancestor in (candidate, *candidate.parents):
        if _dir_id(ancestor, cache) == root_id:
            return candidate.relative_to(ancestor).as_posix()
    return None


def is_said_unlistable(path: str | bytes | os.PathLike[str], project_dir: Path) -> bool:
    """Whether :func:`warn_unlistable_dirs` is going to name a directory that
    holds *path*, or is it. A relative *path* is from a backend that worked in
    *project_dir*, and may have left it since."""
    attempted = _ATTEMPTED.get()
    if attempted is None:
        return False
    place = PurePath(os.path.abspath(project_dir / os.fsdecode(path)))
    cache: dict[PurePath, _DirId | None] = {}
    return any(
        str(one) in attempted
        and _project_relative(str(one), project_dir, cache) is not None
        and _refuses_listing(one)
        for one in (place, *place.parents)
    )


def _name_on_disk(relative: str, project_dir: Path) -> str:
    """The directory *relative* to *project_dir* in the letter case it has on
    disk: one asked for in two letter cases is one."""
    return "/".join(on_disk_parts(project_dir, PurePath(relative).parts)) or relative


def refused_listings(
    attempted: Iterable[str], project_dir: Path
) -> list[tuple[str, str]]:
    """Those of the directories *attempted* (absolute) under *project_dir* that
    the system refuses to list, sorted, each with its name in the project: what
    a process that listed for another one tells it (:func:`note_listed`)."""
    cache: dict[PurePath, _DirId | None] = {}
    found: list[tuple[str, str]] = []
    for path in sorted(attempted):
        relative = _project_relative(path, project_dir, cache)
        if relative is not None and _refuses_listing(PurePath(path)):
            found.append((path, _name_on_disk(relative, project_dir)))
    return found


@contextmanager
def noting_listings(already: Iterable[str] = ()) -> Iterator[set[str]]:
    """Within the block, the directories asked to be listed, *already* among
    them, are added to the set it gives."""
    _install_hook()
    attempted = set(already)
    token = _ATTEMPTED.set(attempted)
    try:
        yield attempted
    finally:
        _ATTEMPTED.reset(token)


def noted_listings() -> list[str]:
    """The directories noted so far in this context, sorted."""
    return sorted(_ATTEMPTED.get() or ())


def note_listed(paths: Iterable[str]) -> None:
    """Add *paths* to the directories noted in this context, if any are."""
    attempted = _ATTEMPTED.get()
    if attempted is not None:
        attempted.update(paths)


def _warn(attempted: set[str], project_dir: Path, unseen: UnseenPayload | None) -> None:
    cache: dict[PurePath, _DirId | None] = {}
    said: set[str] = set()
    for path in sorted(attempted):
        relative = _project_relative(path, project_dir, cache)
        if relative is None:
            continue
        try:
            with os.scandir(path):
                pass
        except OSError as exc:
            if is_missing_errno(exc):
                continue
            relative = _name_on_disk(relative, project_dir)
            if relative in said:
                continue
            said.add(relative)
            if unseen is None or (unseen.excludes and unseen.excludes(relative)):
                warn_dir_unlistable(log, exc, directory=relative, use=DISCOVERY_USE)
                continue
            warn_payload_dir_unlistable(log, exc, directory=relative)
            unseen.directories.add(relative)


@contextmanager
def warn_unlistable_dirs(
    project_dir: Path, unseen: UnseenPayload | None = None
) -> Iterator[None]:
    """Log one ``WARNING:`` per directory under *project_dir* (absolute)
    that the block tried and failed to list; see the module docstring.
    Each is added to *unseen*, when given, unless the backend is known to
    exclude it: the package then gets no hash.

    Nothing is logged when the block raises.
    """
    with noting_listings() as attempted:
        yield
    _warn(attempted, project_dir, unseen)
