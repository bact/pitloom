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
is not the one looked for, and is passed over (:func:`misnamed_distributions`).

See also: :mod:`pitloom.extract.env` (``loom env``, which describes another).
"""

from __future__ import annotations

import email
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from importlib.metadata import (
    Distribution,
    PackageNotFoundError,
    distributions,
)

from packaging.utils import canonicalize_name

from pitloom.core.core_metadata_text import distribution_metadata_text
from pitloom.core.placeholder_words import is_placeholder_word

__all__ = [
    "installed_distribution",
    "installed_packages_on",
    "is_other_name",
    "misnamed_distributions",
]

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


def is_other_name(stated: str, name: str) -> bool:
    """Whether metadata whose ``Name`` is *stated* is of another package than
    *name*, compared as PEP 503 names. A blank one or a placeholder
    (``UNKNOWN``) names none."""
    text = stated.strip()
    return (
        bool(text)
        and not is_placeholder_word("name", text)
        and canonicalize_name(text) != canonicalize_name(name)
    )


def _by_folder(name: str) -> Iterator[tuple[Distribution, str]]:
    """Each installed distribution whose folder is named for *name*, in the
    order of the search path, with the ``Name`` its metadata states."""
    path = _PATH.get()
    if not name:  # every one, to importlib.metadata
        return
    found = (
        distributions(name=name)
        if path is None
        else distributions(name=name, path=list(path))
    )
    for dist in found:
        headers = email.message_from_string(distribution_metadata_text(dist).text)
        yield dist, headers.get("Name", "")


def installed_distribution(name: str) -> Distribution:
    """The installed distribution *name*: the first that
    :func:`importlib.metadata.distributions` finds whose metadata does not
    state the name of another package.

    Raises:
        importlib.metadata.PackageNotFoundError: It is not installed there.
    """
    for dist, stated in _by_folder(name):
        if not is_other_name(stated, name):
            return dist
    raise PackageNotFoundError(name)


def misnamed_distributions(name: str) -> list[tuple[Distribution, str]]:
    """What :func:`installed_distribution` passes over before it finds *name*:
    each distribution, with the name of the other package it states."""
    found = []
    for dist, stated in _by_folder(name):
        if not is_other_name(stated, name):
            break
        found.append((dist, stated.strip()))
    return found
