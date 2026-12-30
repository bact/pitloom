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

import re
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from importlib.metadata import (
    Distribution,
    PackageNotFoundError,
    distributions,
)
from pathlib import Path
from typing import Final

from packaging.utils import canonicalize_name

from pitloom.core.core_metadata_text import distribution_name, located
from pitloom.core.installed_folders import entry_of, files_named
from pitloom.core.placeholder_words import is_placeholder_word

__all__ = [
    "installed_distribution",
    "installed_packages_on",
    "is_other_name",
    "misnamed_folders",
]

#: What an install writes as ``-`` or ``_`` in the name of the folder.
_NOT_IN_FOLDER: Final = re.compile(r"[^A-Za-z0-9.]+")
#: Where to look; ``None``: where the running interpreter does.
_PATH: ContextVar[tuple[str, ...] | None] = ContextVar("installed_path", default=None)
#: What :func:`installed_distribution` found within
#: :func:`installed_packages_on`, by the name asked for; ``None`` outside it.
_FOUND: ContextVar[dict[str, Distribution] | None] = ContextVar(
    "installed_found", default=None
)


@contextmanager
def installed_packages_on(path: Sequence[str] | None) -> Iterator[None]:
    """Look installed packages up in the directories *path* only, in their
    order; ``None``: where the running interpreter looks. Of this thread: one
    started within looks in the latter. A package found is not looked for again
    under that name within it: do not install or remove one meanwhile."""
    token = _PATH.set(None if path is None else tuple(path))
    found = _FOUND.set({})
    try:
        yield
    finally:
        _FOUND.reset(found)
        _PATH.reset(token)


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
    """Whether the file *path* is there and cannot be opened."""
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
    found = _FOUND.get()
    if found is not None and name in found:
        return found[name]
    dist = _find_distribution(name)
    if dist is None:
        raise PackageNotFoundError(name)
    if found is not None:
        found[name] = dist
    return dist


def _find_distribution(name: str) -> Distribution | None:
    """:func:`installed_distribution`, looked for; ``None``: not there."""
    bare = None
    for dist, stated in _by_folder(name):
        if stated is None:
            if any(map(_is_refused, files_named(located(dist, ""), name))):
                return bare or dist
            bare = bare or dist
        elif not is_other_name(stated, name):
            return dist
    return bare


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
            for entry in map(entry_of, files_named(place, name))
            if distribution_name(Distribution.at(entry)) == stated
        ]
        for folder in map(str, entries) if entries else [str(place or "unknown")]:
            found[folder] = stated
    return sorted(found.items())
