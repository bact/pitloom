# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one lookup of an installed package that an SBOM describes: in the
environment Pitloom runs in, or, within :func:`installed_packages_on`, in
another one. A tool of Pitloom's own (:mod:`pitloom.core.installed_tool`) is
always looked up in the former.

See also: :mod:`pitloom.extract.env` (``loom env``, which describes another).
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from importlib.metadata import (
    Distribution,
    PackageNotFoundError,
    distribution,
    distributions,
)

__all__ = ["installed_distribution", "installed_packages_on", "installed_version"]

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


def installed_distribution(name: str) -> Distribution:
    """The installed distribution *name*, as
    :func:`importlib.metadata.distribution` finds it.

    Raises:
        importlib.metadata.PackageNotFoundError: It is not installed there.
    """
    path = _PATH.get()
    if path is None:
        return distribution(name)
    for found in distributions(name=name, path=list(path)):
        return found
    raise PackageNotFoundError(name)


def installed_version(name: str) -> str:
    """The version of :func:`installed_distribution`; raises as
    :func:`importlib.metadata.version` does."""
    return installed_distribution(name).version
