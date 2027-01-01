# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one lookup of an installed package that an SBOM describes: in the
environment Pitloom runs in, or, within :func:`installed_packages_on`, in
another one. A tool of Pitloom's own (:mod:`pitloom.core.installed_tool`) is
always looked up in the former.

``importlib.metadata`` goes by the name of the folder. One whose own metadata
states another package's name (``other-1.0.dist-info`` with ``Name: notother``)
is not the one looked for, and is passed over (:func:`misnamed_folders`).

See also: :mod:`pitloom.extract.env` (``loom env``, which describes another).
"""

from __future__ import annotations

import os
import re
import sys
import zipfile
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from importlib.metadata import (
    Distribution,
    PackageNotFoundError,
    PathDistribution,
    distributions,
)
from pathlib import Path
from typing import Any, Final

from packaging.utils import canonicalize_name

from pitloom.core.core_metadata_text import distribution_name, located
from pitloom.core.installed_folders import (
    egg_as_folder,
    entry_of,
    files_named,
    of_folder,
)
from pitloom.core.path_probe import is_special_file
from pitloom.core.placeholder_words import is_placeholder_word

__all__ = [
    "installed_distribution",
    "installed_packages_on",
    "installed_path",
    "is_other_name",
    "misnamed_folders",
]

#: What an install writes as ``-`` or ``_`` in the name of the folder.
_NOT_IN_FOLDER: Final = re.compile(r"[^A-Za-z0-9.]+")
#: Where to look; ``None``: where the running interpreter does.
_PATH: ContextVar[tuple[str, ...] | None] = ContextVar("installed_path", default=None)


@contextmanager
def installed_packages_on(path: Sequence[str] | None) -> Iterator[None]:
    """Look installed packages up in the directories *path* only, in their
    order; ``None``: where the running interpreter looks. Of this thread: one
    started within looks in the latter."""
    token = _PATH.set(None if path is None else tuple(path))
    try:
        yield
    finally:
        _PATH.reset(token)


def installed_path() -> tuple[str, ...]:
    """The directories an installed package is looked up in, in their order;
    ``""``, the current one to Python, as ``"."``."""
    path = _PATH.get()
    return tuple(one or os.curdir for one in (sys.path if path is None else path))


def _spelt(name: str) -> str:
    """*name* as the folder of its metadata spells it, in PEP 503 form: an old
    ``Name: two words`` is in ``two_words-1.0.dist-info``."""
    return canonicalize_name(_NOT_IN_FOLDER.sub("-", name))


def is_other_name(stated: str, name: str) -> bool:
    """Whether metadata whose ``Name`` is *stated* is of another package than
    *name*, compared as PEP 503 names, and as the folder spells them. A blank
    one or a placeholder (``UNKNOWN``) names none."""
    text = stated.strip()
    return (
        bool(text)
        and not is_placeholder_word("name", text)
        and _spelt(text) != _spelt(name)
    )


def _by_folder(name: str) -> Iterator[tuple[Distribution, str | None]]:
    """Each installed distribution whose folder is named for *name*, in the
    order of the search path, with the ``Name`` its metadata states
    (:func:`~pitloom.core.core_metadata_text.distribution_name`)."""
    path = _PATH.get()
    if not name:  # every one, to importlib.metadata
        return
    found = (
        distributions(name=name)
        if path is None
        else distributions(name=name, path=list(path))
    )
    for dist in found:
        yield dist, distribution_name(dist)


def _is_refused(path: Path) -> bool:
    """Whether the file *path* is there and cannot be opened, or is no regular
    file, which is not."""
    if is_special_file(path):
        return True
    try:
        path.open("rb").close()
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return False


def installed_distribution(name: str) -> Distribution:
    """The installed distribution *name*: the first that
    :func:`importlib.metadata.distributions` finds whose metadata does not
    state the name of another package. One with no metadata (a folder an
    uninstall left) is the last choice, but for one whose file cannot be
    opened: what it holds is not known.

    Raises:
        importlib.metadata.PackageNotFoundError: It is not installed there.
    """
    bare = None
    for dist, stated in _by_folder(name):
        if stated is None:
            if any(map(_is_refused, files_named(located(dist, ""), name))):
                return bare or dist
            bare = bare or dist
        elif not is_other_name(stated, name):
            return dist
    if bare is None:
        raise PackageNotFoundError(name)
    return bare


def _in_archive(place: Any) -> bool:
    """Whether *place* is a path in a ZIP archive: a :class:`zipfile.Path`, or
    the ``zipp.Path`` that the finder of the ``importlib_metadata`` backport
    gives, once any package has imported it, on every version of Python."""
    return isinstance(getattr(place, "root", None), zipfile.ZipFile)


def _entries_named(place: Any, name: str) -> list[Any]:
    """The path of each folder named for *name* in *place*, a directory of the
    system or of a ZIP archive (:func:`_in_archive`); none for another."""
    if not _in_archive(place):
        return [entry_of(file) for file in files_named(place, name)]
    wanted = canonicalize_name(name)
    return [
        one
        for one in place.iterdir()
        if one.name.endswith((".dist-info", ".egg-info"))
        and canonicalize_name(of_folder(Path(one.name))) == wanted
    ]


def _by_place(place: Any, name: str) -> list[Any]:
    """*place* itself, where no folder in it is named for *name*: an ``.egg`` that
    is, or what a finder of its own says. Python finds ``acme-kit`` for ``acme``
    in an archive too, and there none is."""
    egg = egg_as_folder(str(place).rstrip("/"))
    if egg is not None:
        is_named = canonicalize_name(of_folder(egg)) == canonicalize_name(name)
        return [place] if is_named else []
    return [] if _in_archive(place) else [place or "unknown"]


def misnamed_folders(name: str) -> list[tuple[str, str]]:
    """The folders :func:`installed_distribution` passes over before it finds
    *name*, as each states the name of another package: the path, and that
    name. ``unknown`` for one whose finder cannot say where it is."""
    found: dict[str, str] = {}
    for dist, stated in _by_folder(name):
        if stated is None:
            continue
        if not is_other_name(stated, name):
            break
        place = located(dist, "")
        entries = [
            entry
            for entry in _entries_named(place, name)
            if distribution_name(PathDistribution(entry)) == stated
        ]
        for folder in entries or _by_place(place, name):
            # A folder of an archive, and the archive itself, end in a slash.
            found[str(folder).rstrip("/").removesuffix(os.sep)] = stated
    return sorted(found.items())
