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

The metadata file of one dependency, not read either, is found the same way
(:func:`unread_metadata`).

See also: :mod:`pitloom.extract.env` (the list itself).
"""

from __future__ import annotations

import email.parser
import json
import logging
import os
import re
import subprocess  # nosec B404
from collections.abc import Iterable, Iterator
from importlib.metadata import distribution
from pathlib import Path
from typing import Any, Final, NamedTuple

from packaging.utils import canonicalize_name

from pitloom.core import claim as cm
from pitloom.core.claim.outcome_names import (
    REASON_OVER_READER_FIELD_LIMIT,
    REASON_SOURCE_MALFORMED,
)
from pitloom.core.core_metadata_text import REPLACEMENT
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.wheel_dist_info import HeaderBlockOverCap, read_header_block
from pitloom.messages.metadata import (
    METADATA_ABSENT,
    METADATA_NO_NAME,
    METADATA_NOT_UTF8,
    METADATA_OVER_CAP,
    METADATA_REFUSED,
    warn_package_left_out,
)

log = logging.getLogger(__name__)

#: The metadata file of each kind of folder an install writes.
_METADATA_FILE: Final = {".dist-info": "METADATA", ".egg-info": "PKG-INFO"}
#: The project in the name of such a folder: ``acme-1.0``, ``acme-1.0-py3.8``.
_FOLDER_NAME: Final = re.compile(r"(.+)-\d[^-]*(?:-py[\d.]+.*)?")
#: What the interpreter prints: where it looks, as ``pipdeptree`` asks it.
_PRINT_PATH: Final = "import json, sys; print(json.dumps([p for p in sys.path if p]))"


def search_path(python: str) -> list[str]:
    """Where the interpreter *python* looks for installed packages: its own
    ``sys.path`` without the current directory, which ``pipdeptree`` leaves
    out (4.2.23; 4.2.3 looks there too). ``[]`` when it cannot say."""
    try:
        done = subprocess.run(  # nosec B603
            [python, "-c", _PRINT_PATH], capture_output=True, check=True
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


def _left_out(path: Path, listed: set[str]) -> _Problem | None:
    """Why the package of the metadata file *path* is not in *listed*;
    ``None`` when it is, or when nothing is wrong with the file. Its ``Name``
    says which package it is, else its folder does."""
    block, problem = _headers(path)
    name = _name_in(block)
    if problem is None and (not name or REPLACEMENT in name):
        problem = _Problem(METADATA_NO_NAME, METADATA_NO_NAME)
    if problem is None:
        return None
    named = {name, _of_folder(path)}
    return None if listed & {canonicalize_name(one) for one in named} else problem


def _of_folder(path: Path) -> str:
    """The project the folder of the metadata file *path* is named for."""
    stem = _folder_name(path).rpartition(".")[0]
    of_folder = _FOLDER_NAME.fullmatch(stem)
    return of_folder[1] if of_folder else stem


def _name_in(block: bytes) -> str:
    """The ``Name`` in the header *block*, ``""`` for none."""
    # pipdeptree reads past a byte-order mark too (4.2.23).
    text = block.decode("utf-8", errors="replace").removeprefix("\ufeff")
    return (email.parser.HeaderParser().parsestr(text).get("Name") or "").strip()


def _in_use(name: str) -> Path | None:
    """The metadata file, there or not, of the package *name* that
    :mod:`importlib.metadata` uses where Pitloom runs, never that of a later
    copy; ``None`` for one that is in no folder (in a ZIP archive, or of a
    finder of its own)."""
    try:
        folder: Any = distribution(name).locate_file("")
        order = os.listdir(folder)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        return None
    wanted = canonicalize_name(name)
    found = [
        path
        for path in _metadata_files([os.fspath(folder)])
        if canonicalize_name(_of_folder(path)) == wanted
    ]
    # Of two in one folder, the first listed, as there.
    return min(found, key=lambda one: order.index(_folder_name(one)), default=None)


def unread_metadata(name: str) -> tuple[Path, str] | None:
    """The metadata file of the package *name*, installed where Pitloom
    runs, when it cannot be opened or is empty, and why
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
    """The list of installed files (``RECORD``) of the package *name*,
    installed where Pitloom runs, when the system refuses to open it;
    ``None`` otherwise."""
    path = _in_use(name)
    if path is None or path.name == _folder_name(path):
        return None
    record = path.with_name("RECORD")
    try:
        record.open("rb").close()
    except OSError as exc:
        return None if is_missing_errno(exc) else record
    return None


def packages_left_out(
    env_tree: list[dict[str, Any]], python: str
) -> tuple[cm.SourceOutcome, ...]:
    """The outcome of each metadata file that kept its package out of
    *env_tree* (``pipdeptree``'s list of the environment of *python*), each
    with one ``WARNING:``. A package *env_tree* has from another folder is
    not left out."""
    listed: set[str] = {canonicalize_name(node["package"]["key"]) for node in env_tree}
    outcomes = []
    for path in _metadata_files(search_path(python)):
        problem = _left_out(path, listed)
        if problem is None:
            continue
        warn_package_left_out(log, file=path, problem=problem.why)
        folder = _folder_name(path)
        label = folder if path.name == folder else f"{folder}/{path.name}"
        outcomes.append(
            cm.SourceOutcome(
                source=cm.SourceRef(label=label, kind=cm.KIND_ENVIRONMENT),
                outcome=cm.OUTCOME_FAILED,
                reason=_REASONS.get(problem.why, REASON_SOURCE_MALFORMED),
                note=problem.note,
            )
        )
    return tuple(outcomes)
