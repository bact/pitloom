# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``.dist-info`` and ``.egg-info`` folders an install writes, by name.

See also: :mod:`pitloom.core.installed_packages` (the one of a package that is
used), :mod:`pitloom.extract.env_left_out` (the others).
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Final

from packaging.utils import canonicalize_name

__all__ = [
    "egg_as_folder",
    "entry_of",
    "files_named",
    "folder_name",
    "folder_version",
    "is_source_egg_info",
    "metadata_files",
    "listed_once",
    "of_folder",
]

#: The metadata file of each kind of folder an install writes.
_METADATA_FILE: Final = {".dist-info": "METADATA", ".egg-info": "PKG-INFO"}
#: The project in the name of such a folder: ``acme-1.0``, ``acme-1.0-py3.8``.
_FOLDER_NAME: Final = re.compile(r"(.+)-(\d[^-]*)(?:-py[\d.]+.*)?")

#: The files of each directory by project, within :func:`listed_once`.
_LISTED: ContextVar[dict[str, dict[str, list[Path]]] | None] = ContextVar(
    "listed_folders", default=None
)


@contextmanager
def listed_once() -> Iterator[None]:
    """Have :func:`files_named` list a directory once, however many names are
    asked for; what changes in it meanwhile is not seen."""
    token = _LISTED.set({})
    try:
        yield
    finally:
        _LISTED.reset(token)


def metadata_files(folders: Iterable[str]) -> Iterator[Path]:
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


def folder_name(path: Path) -> str:
    """The folder of the metadata file *path*, or the file itself for an
    entry that is one."""
    return path.name if path.suffix in _METADATA_FILE else path.parent.name


def entry_of(path: Path) -> Path:
    """The path of :func:`folder_name`."""
    return path if path.name == folder_name(path) else path.parent


def of_folder(path: Path) -> str:
    """The project the folder of the metadata file *path* is named for."""
    stem = folder_name(path).rpartition(".")[0]
    match = _FOLDER_NAME.fullmatch(stem)
    return match[1] if match else stem


def folder_version(path: Path) -> str | None:
    """The version in the name of the folder of the metadata file *path*, as
    the folder spells it; ``None`` for none."""
    match = _FOLDER_NAME.fullmatch(folder_name(path).rpartition(".")[0])
    return match[2] if match else None


def egg_as_folder(path: str) -> Path | None:
    """The ``.egg`` *path*, a directory or an archive, spelt as the folder an
    install makes of it (``acme-1.0-py3.8.egg-info``), whose name holds the same;
    ``None`` for any other path."""
    is_egg = path.lower().endswith(".egg")
    return Path(path).with_suffix(".egg-info") if is_egg else None


def is_source_egg_info(path: Path) -> bool:
    """Whether the metadata file *path* is of the ``.egg-info`` a build leaves
    in a source tree, whose name has no version (``acme.egg-info``); the one of
    an install has (``acme-1.0-py3.8.egg-info``)."""
    stem, _, kind = folder_name(path).rpartition(".")
    return kind == "egg-info" and _FOLDER_NAME.fullmatch(stem) is None


def files_named(place: object, name: str) -> list[Path]:
    """The metadata file, there or not, of each folder in the directory *place*
    that is named for the package *name*; none for a *place* that is no path."""
    if not isinstance(place, (str, os.PathLike)):  # listdir(None) lists "."
        return []
    folder = os.fspath(place)
    listed = _LISTED.get()
    by_name = None if listed is None else listed.get(folder)
    if by_name is None:
        found: dict[str, list[Path]] = {}
        for path in metadata_files([folder]):
            found.setdefault(canonicalize_name(of_folder(path)), []).append(path)
        by_name = found
        if listed is not None:
            listed[folder] = found
    return list(by_name.get(canonicalize_name(name), ()))
