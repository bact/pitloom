# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The installed packages ``pipdeptree`` leaves out of its list.

It passes over a package whose metadata headers are not UTF-8, or whose
metadata file cannot be opened, is not there or names no package, and says
nothing under any ``--warn`` setting (measured with 4.2.23). Pitloom does not
add such a package: every package and every edge of the SBOM is what
``pipdeptree`` reported, and the edges of one it did not read are unknown. It
says which one is missing, and the root package's provenance records it.

``pipdeptree`` also passes over metadata in a form no current tool writes (a
``.dist-info`` that is a file, a folder in capitals, a ``Name`` on a line of its
own, bare CR line ends). Pitloom does not look for these.

Of a package installed twice it lists one, the first Python finds, and is
silent too: each other copy is said (:func:`say_other_copies`).

The metadata file of one dependency, not read either, is found the same way
(:func:`unread_metadata`).

See also: :mod:`pitloom.extract.env` (the list itself).
"""

from __future__ import annotations

import email
import json
import logging
import os
import subprocess  # nosec B404
from collections.abc import Iterable, Sequence
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from typing import Any, Final, NamedTuple

from packaging.utils import canonicalize_name

from pitloom.core import claim as cm
from pitloom.core.child_cwd import child_environ, empty_dir
from pitloom.core.claim.outcome_names import (
    REASON_OVER_READER_FIELD_LIMIT,
    REASON_SOURCE_MALFORMED,
)
from pitloom.core.core_metadata_text import (
    OLD_FILE_LISTS,
    REPLACEMENT,
    distribution_metadata_text,
    located,
)
from pitloom.core.installed_folders import (
    entry_of,
    files_named,
    folder_name,
    is_source_egg_info,
    metadata_files,
    of_folder,
)
from pitloom.core.installed_packages import installed_distribution, is_other_name
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_probe import is_special_file
from pitloom.core.timed_run import LIMIT_SECONDS, run_timed
from pitloom.extract.installed_headers import (
    HeaderProblem,
    given_name,
    header_block,
    stated_name,
)
from pitloom.messages.dependencies import (
    environment_timed_out,
    warn_package_name_unusable,
    warn_package_version_unusable,
)
from pitloom.messages.metadata import (
    METADATA_ABSENT,
    METADATA_HEADERS_OVER_CAP,
    METADATA_NO_NAME,
    METADATA_OVER_CAP,
    METADATA_REFUSED,
    warn_other_copy,
    warn_package_left_out,
)

log = logging.getLogger(__name__)

#: What the interpreter prints: where it looks, as ``pipdeptree`` asks it.
_PRINT_PATH: Final = "import json, sys; print(json.dumps([p for p in sys.path if p]))"


def search_path(python: str) -> list[str]:
    """Where the interpreter *python* looks for installed packages: its own
    ``sys.path`` without the current directory, which ``pipdeptree`` leaves
    out (4.2.23; 4.2.3 looks there too). ``[]`` when it cannot say.

    Raises:
        pitloom.messages.CodedRuntimeError: It did not answer within the time
            limit (``environment-unreadable``): what the listing leaves out
            would not be known, and nothing would say so.
    """
    try:
        with empty_dir() as cwd:
            done = run_timed([python, "-c", _PRINT_PATH], cwd=cwd, env=child_environ())
        found = json.loads(done.stdout)
    except subprocess.TimeoutExpired as exc:
        raise environment_timed_out(python, LIMIT_SECONDS) from exc
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        reraise_internal(exc)
        log.debug("no search path of %s: %s", python, type(exc).__name__)
        return []
    return [one for one in found if isinstance(one, str)]


#: The reason of the outcome of each problem that is not of the content.
_REASONS: Final = {
    METADATA_REFUSED: cm.REASON_FILE_UNREADABLE,
    METADATA_ABSENT: cm.REASON_FILE_UNREADABLE,
    METADATA_OVER_CAP: REASON_OVER_READER_FIELD_LIMIT,
}


def _left_out(path: Path, listed: set[str]) -> tuple[HeaderProblem, str | None] | None:
    """Why the package of the metadata file *path* is not in *listed*, and the
    ``key`` ``pipdeptree`` gives it, ``None`` for a file it does not read;
    ``None`` when it is, or when nothing is wrong with the file. Its ``Name``
    says which package it is, else its folder does."""
    block, problem = header_block(path)
    text = block.decode("utf-8", errors="replace")
    # A name on the first line, behind a byte-order mark, is none to pipdeptree.
    name = given_name(text)
    if problem is None and (not name.strip() or REPLACEMENT in name):
        problem = HeaderProblem(METADATA_NO_NAME, METADATA_NO_NAME)
    if problem is None:
        return None
    if listed & {canonicalize_name(one) for one in (name, of_folder(path))}:
        return None
    read = problem.why in (METADATA_NO_NAME, METADATA_OVER_CAP)
    return problem, canonicalize_name(name) if read else None


def _in_use(name: str) -> Path | None:
    """The metadata file, there or not, of the package *name* that
    :func:`~pitloom.core.installed_packages.installed_distribution` finds, never
    that of a later copy; ``None`` for one that is in no folder (in a ZIP
    archive, or of a finder of its own)."""
    try:
        folder = located(installed_distribution(name), "")
        if not isinstance(folder, (str, os.PathLike)):  # listdir(None) lists "."
            return None
        order = os.listdir(folder)
    except (PackageNotFoundError, OSError, ValueError) as exc:
        reraise_internal(exc)
        return None
    found = []
    for path in files_named(folder, name):
        block, problem = header_block(path)
        if not is_other_name(stated_name(block), name):
            is_bare = not block and (problem is None or problem.why == METADATA_ABSENT)
            found.append((is_bare, order.index(folder_name(path)), path))
    # Of two in one folder, the first listed that has metadata, as there.
    return min(found)[-1] if found else None


def unread_metadata(name: str) -> tuple[Path, str] | None:
    """The metadata file of the package *name*, where
    :func:`~pitloom.core.installed_packages.installed_distribution` looks, when
    it cannot be opened, is empty or has headers over the cap, and why
    (:data:`~pitloom.messages.metadata.METADATA_REFUSED`,
    :data:`~pitloom.messages.metadata.METADATA_ABSENT`, or for an empty one
    :data:`~pitloom.messages.metadata.METADATA_NO_NAME`, or
    :data:`~pitloom.messages.metadata.METADATA_HEADERS_OVER_CAP`); ``None``
    otherwise."""
    path = _in_use(name)
    if path is None:
        return None
    block, problem = header_block(path)
    if problem is None and not block:
        return path, METADATA_NO_NAME
    if problem is not None and problem.cap:
        return path, METADATA_HEADERS_OVER_CAP
    if problem is not None and problem.why in (METADATA_REFUSED, METADATA_ABSENT):
        return path, problem.why
    return None


def refused_record(name: str) -> Path | None:
    """The list of installed files (``RECORD``, or for one without any
    text there, one of :data:`~pitloom.core.core_metadata_text.OLD_FILE_LISTS`)
    of the package *name*, where
    :func:`~pitloom.core.installed_packages.installed_distribution` looks, when
    the system refuses to open it, or it is no regular file; ``None``
    otherwise."""
    path = _in_use(name)
    if path is None or path.name == folder_name(path):
        return None
    is_listed = False
    for one in ("RECORD", *OLD_FILE_LISTS):
        record = path.with_name(one)
        if is_special_file(record):  # then none of them is read
            return record
        try:
            with record.open("rb") as opened:
                is_listed = bool(opened.read(1))
        except FileNotFoundError:
            continue
        except OSError:  # a looped link too
            if not is_listed:
                return record
        if one == "RECORD" and is_listed:
            break  # the others are not looked at
    return None


def packages_left_out(
    env_tree: list[dict[str, Any]], folders: Iterable[str], unnamed: Sequence[str] = ()
) -> tuple[cm.SourceOutcome, ...]:
    """The outcome of each metadata file that kept its package out of
    *env_tree* (``pipdeptree``'s list of the environment
    whose :func:`search_path` is *folders*), each
    with one ``WARNING:``. A package *env_tree* has from another folder is
    not left out. The same for each of *unnamed* (the ``key`` of a package
    ``pipdeptree`` lists that is not in *env_tree*, for its name) no such file
    accounts for."""
    listed: set[str] = {canonicalize_name(node["package"]["key"]) for node in env_tree}
    outcomes = []
    unsaid = list(unnamed)
    for path in metadata_files(folders):
        found = _left_out(path, listed)
        if found is None:
            continue
        problem, key = found
        if key in unsaid:
            unsaid.remove(key)
        warn_package_left_out(log, file=path, problem=problem.why)
        folder = folder_name(path)
        label = folder if path.name == folder else f"{folder}/{path.name}"
        reason = _REASONS.get(problem.why, REASON_SOURCE_MALFORMED)
        outcomes.append(_failed(label, reason, problem.note))
    for key in unsaid:
        warn_package_name_unusable(log, package=key)
        outcomes.append(
            _failed("pipdeptree", REASON_SOURCE_MALFORMED, METADATA_NO_NAME)
        )
    return tuple(outcomes)


class _Copy(NamedTuple):
    """One installed copy of a package: its metadata file, and the version it
    states; ``None`` when ``pipdeptree`` cannot read the file."""

    path: Path
    version: str | None


def _copies(folders: Iterable[str], names: Iterable[str]) -> dict[str, list[_Copy]]:
    """The installed copies of each of *names*, PEP 503 names, in *folders*."""
    found: dict[str, list[_Copy]] = {name: [] for name in names}
    for path in metadata_files(folders):
        block, problem = header_block(path)
        name = canonicalize_name(stated_name(block) or of_folder(path))
        # A folder with no metadata file holds no installed copy.
        absent = problem is not None and problem.why == METADATA_ABSENT
        if name in found and not absent:
            headers = email.message_from_bytes(block)
            version = str(headers.get("Version", "")).strip()
            found[name].append(_Copy(path, None if problem else version))
    return found


def _described(name: str, version: str, copies: Sequence[_Copy]) -> _Copy:
    """The one of *copies* of the package *name* that ``pipdeptree`` lists, at
    *version*: the first that states it, but the one its details are read from
    (:func:`_in_use`) where that is one of them."""
    listed = [one for one in copies if one.version == version] or copies
    in_use = _in_use(name)
    return next((one for one in listed if one.path == in_use), listed[0])


def _is_build_leftover(one: _Copy, other: _Copy) -> bool:
    """Whether *one* and *other* are of one install: the ``.egg-info`` of a
    source tree on the search path
    (:func:`~pitloom.core.installed_folders.is_source_egg_info`), which may be of
    an earlier version, beside what the editable install made from it wrote."""
    return is_source_egg_info(one.path) != is_source_egg_info(other.path)


def say_other_copies(env_tree: list[dict[str, Any]], folders: Iterable[str]) -> None:
    """One ``WARNING:`` for each installed copy, in *folders*, of a package of
    *env_tree* but the one ``pipdeptree`` lists (:func:`_described`)."""
    versions: dict[str, str] = {
        canonicalize_name(node["package"]["key"]): str(
            node["package"].get("installed_version", "")
        )
        for node in env_tree
    }
    for name, copies in _copies(folders, versions).items():
        if len(copies) < 2:
            continue
        kept = _described(name, versions[name], copies)
        entry = entry_of(kept.path)
        same = os.path.realpath(entry)
        for copy in copies:
            if _is_build_leftover(copy, kept):
                continue
            # A link to the folder described is no other copy.
            if os.path.realpath(entry_of(copy.path)) != same:
                warn_other_copy(
                    log,
                    file=copy.path,
                    package=name,
                    described=(entry.name, os.fspath(entry.parent)),
                )


def _failed(label: str, reason: str, note: str) -> cm.SourceOutcome:
    return cm.SourceOutcome(
        source=cm.SourceRef(label=label, kind=cm.KIND_ENVIRONMENT),
        outcome=cm.OUTCOME_FAILED,
        reason=reason,
        note=note,
    )


def say_versions_left_out(packages: Iterable[str]) -> None:
    """One ``WARNING:`` for each of *packages* (the ``key`` of one whose
    version ``pipdeptree`` gives with U+FFFD, so that none is stated) whose
    metadata Pitloom reads another way. Where it reads U+FFFD too, or cannot
    decode it, the line of that file says it, as the package is described
    (:func:`~pitloom.core.core_metadata_text.say_core_metadata`)."""
    for key in packages:
        try:
            unstated = distribution_metadata_text(installed_distribution(key)).unstated
        except PackageNotFoundError:
            unstated = ()
        if "version" not in unstated:
            warn_package_version_unusable(log, package=key)
