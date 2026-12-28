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
import re
import subprocess  # nosec B404
from collections.abc import Iterable, Iterator, Sequence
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
    REPLACEMENT,
    distribution_metadata_text,
    located,
)
from pitloom.core.installed_packages import installed_distribution, is_other_name
from pitloom.core.internal_error import reraise_internal
from pitloom.core.wheel_dist_info import HeaderBlockOverCap, read_header_block
from pitloom.messages.dependencies import (
    warn_package_name_unusable,
    warn_package_version_unusable,
)
from pitloom.messages.metadata import (
    METADATA_ABSENT,
    METADATA_NO_NAME,
    METADATA_NOT_UTF8,
    METADATA_OVER_CAP,
    METADATA_REFUSED,
    warn_other_copy,
    warn_package_left_out,
)

log = logging.getLogger(__name__)

#: The metadata file of each kind of folder an install writes.
_METADATA_FILE: Final = {".dist-info": "METADATA", ".egg-info": "PKG-INFO"}
#: The project in the name of such a folder: ``acme-1.0``, ``acme-1.0-py3.8``.
_FOLDER_NAME: Final = re.compile(r"(.+)-\d[^-]*(?:-py[\d.]+.*)?")
#: How ``pipdeptree`` reads a ``Name`` (:func:`_given_name`).
_EMPTY_LINE: Final = re.compile(r"\n\r?\n")
_NAME: Final = re.compile(r"^name:((?:[^\n]|\n[ \t])*)", re.IGNORECASE | re.MULTILINE)
#: White space there; :meth:`str.strip` takes U+001C to U+001F too.
_SPACE: Final = (
    "\t\n\v\f\r \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008"
    "\u2009\u200a\u2028\u2029\u202f\u205f\u3000"
)
_CONTROL: Final = re.compile(r"[\x00-\x08\x0a-\x1f\x7f-\x9f]")
#: What the interpreter prints: where it looks, as ``pipdeptree`` asks it.
_PRINT_PATH: Final = "import json, sys; print(json.dumps([p for p in sys.path if p]))"


def search_path(python: str) -> list[str]:
    """Where the interpreter *python* looks for installed packages: its own
    ``sys.path`` without the current directory, which ``pipdeptree`` leaves
    out (4.2.23; 4.2.3 looks there too). ``[]`` when it cannot say."""
    try:
        with empty_dir() as cwd:
            done = subprocess.run(  # nosec B603
                [python, "-c", _PRINT_PATH],
                capture_output=True,
                check=True,
                cwd=cwd,
                env=child_environ(),
            )
        found = json.loads(done.stdout)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        reraise_internal(exc)
        log.debug("no search path of %s: %s", python, type(exc).__name__)
        return []
    return [one for one in found if isinstance(one, str)]


def _metadata_files(folders: Iterable[str]) -> Iterator[Path]:
    """The metadata file, there or not, of each package installed in
    *folders*, the folders in their order, once each, and their packages by
    name. A folder ``~acme`` is what an interrupted ``pip`` left behind."""
    seen = set()
    for folder in folders:
        real = os.path.normcase(os.path.realpath(folder))
        if real in seen:
            continue
        seen.add(real)
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            continue  # a zip, or an entry that is not there
        for name in names:
            path = Path(folder, name)
            file = _METADATA_FILE.get(path.suffix)
            if file is not None and not name.startswith("~"):
                # An old install writes the .egg-info as one file.
                yield path / file if os.path.isdir(path) else path


#: The reason of the outcome of each problem that is not of the content.
_REASONS: Final = {
    METADATA_REFUSED: cm.REASON_FILE_UNREADABLE,
    METADATA_ABSENT: cm.REASON_FILE_UNREADABLE,
    METADATA_OVER_CAP: REASON_OVER_READER_FIELD_LIMIT,
}


class _Problem(NamedTuple):
    """What keeps a package out of the list: a word of the ``WARNING:``, and
    the outcome's note where that says more."""

    why: str
    note: str


def _headers(path: Path) -> tuple[bytes, _Problem | None]:
    """The header block of the metadata file *path*, and what is wrong with
    the file when ``pipdeptree`` cannot read it. It reads no further. A
    block over the cap is judged by its part up to there; with nothing wrong
    in that, what is wrong is not known, and the note names the cap."""
    over_cap = None
    try:
        with path.open("rb") as stream:
            block = read_header_block(stream)
    except FileNotFoundError:
        return b"", _Problem(METADATA_ABSENT, METADATA_ABSENT)
    except OSError:
        return b"", _Problem(METADATA_REFUSED, METADATA_REFUSED)
    except HeaderBlockOverCap as over:
        block = over.read
        over_cap = _Problem(METADATA_OVER_CAP, f"cause not known, {over}")
    try:
        block.decode("utf-8")
    except UnicodeDecodeError:
        return block, _Problem(METADATA_NOT_UTF8, METADATA_NOT_UTF8)
    return block, over_cap


def _folder_name(path: Path) -> str:
    """The folder of the metadata file *path*, or the file itself for an
    entry that is one."""
    return path.name if path.suffix in _METADATA_FILE else path.parent.name


def _given_name(headers: str) -> str:
    """The ``Name`` as ``pipdeptree`` gives it (4.2.23): of the first line that
    has one, whatever the lines before it are, up to an empty line; the lines
    it is folded over trimmed and joined with a space, then any control
    character but a tab as U+FFFD."""
    found = _NAME.search(_EMPTY_LINE.split(headers, maxsplit=1)[0])
    if found is None:
        return ""
    lines = (line.strip(_SPACE) for line in found[1].split("\n"))
    return _CONTROL.sub(REPLACEMENT, " ".join(lines))


def _left_out(path: Path, listed: set[str]) -> tuple[_Problem, str | None] | None:
    """Why the package of the metadata file *path* is not in *listed*, and the
    ``key`` ``pipdeptree`` gives it, ``None`` for a file it does not read;
    ``None`` when it is, or when nothing is wrong with the file. Its ``Name``
    says which package it is, else its folder does."""
    block, problem = _headers(path)
    text = block.decode("utf-8", errors="replace")
    # A name on the first line, behind a byte-order mark, is none to pipdeptree.
    name = _given_name(text)
    if problem is None and (not name.strip() or REPLACEMENT in name):
        problem = _Problem(METADATA_NO_NAME, METADATA_NO_NAME)
    if problem is None:
        return None
    if listed & {canonicalize_name(one) for one in (name, _of_folder(path))}:
        return None
    read = problem.why in (METADATA_NO_NAME, METADATA_OVER_CAP)
    return problem, canonicalize_name(name) if read else None


def _of_folder(path: Path) -> str:
    """The project the folder of the metadata file *path* is named for."""
    stem = _folder_name(path).rpartition(".")[0]
    of_folder = _FOLDER_NAME.fullmatch(stem)
    return of_folder[1] if of_folder else stem


def _stated_name(block: bytes) -> str:
    """The ``Name`` in the header *block* of a metadata file, ``""`` for none
    that can be read."""
    name = _given_name(block.decode("utf-8", errors="replace")).strip()
    return "" if REPLACEMENT in name else name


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
    wanted = canonicalize_name(name)
    found = [
        path
        for path in _metadata_files([os.fspath(folder)])
        if canonicalize_name(_of_folder(path)) == wanted
        and not is_other_name(_stated_name(_headers(path)[0]), name)
    ]
    # Of two in one folder, the first listed, as there.
    return min(found, key=lambda one: order.index(_folder_name(one)), default=None)


def unread_metadata(name: str) -> tuple[Path, str] | None:
    """The metadata file of the package *name*, where
    :func:`~pitloom.core.installed_packages.installed_distribution` looks, when
    it cannot be opened or is empty, and why
    (:data:`~pitloom.messages.metadata.METADATA_REFUSED`,
    :data:`~pitloom.messages.metadata.METADATA_ABSENT`, or for an empty one
    :data:`~pitloom.messages.metadata.METADATA_NO_NAME`); ``None`` otherwise."""
    path = _in_use(name)
    if path is None:
        return None
    block, problem = _headers(path)
    if problem is None and not block:
        return path, METADATA_NO_NAME
    if problem is not None and problem.why in (METADATA_REFUSED, METADATA_ABSENT):
        return path, problem.why
    return None


def refused_record(name: str) -> Path | None:
    """The list of installed files (``RECORD``) of the package *name*, where
    :func:`~pitloom.core.installed_packages.installed_distribution` looks, when
    the system refuses to open it; ``None`` otherwise."""
    path = _in_use(name)
    if path is None or path.name == _folder_name(path):
        return None
    record = path.with_name("RECORD")
    try:
        record.open("rb").close()
    except FileNotFoundError:
        return None
    except OSError:  # a looped link too
        return record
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
    for path in _metadata_files(folders):
        found = _left_out(path, listed)
        if found is None:
            continue
        problem, key = found
        if key in unsaid:
            unsaid.remove(key)
        warn_package_left_out(log, file=path, problem=problem.why)
        folder = _folder_name(path)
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
    for path in _metadata_files(folders):
        block, problem = _headers(path)
        name = canonicalize_name(_stated_name(block) or _of_folder(path))
        if name in found:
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
    source tree on the search path beside the ``.dist-info`` of the editable
    install made from it."""
    kinds = {os.path.splitext(_folder_name(copy.path))[1] for copy in (one, other)}
    return one.version == other.version and len(kinds) == len(_METADATA_FILE)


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
        folder = _folder_name(kept.path)
        place = kept.path.parent if kept.path.name == folder else kept.path.parents[1]
        for copy in copies:
            if copy is not kept and not _is_build_leftover(copy, kept):
                warn_other_copy(
                    log,
                    file=copy.path,
                    package=name,
                    described=(folder, os.fspath(place)),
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
