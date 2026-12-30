# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ZIP archive on ``sys.path`` for the length of a test.

:mod:`importlib.metadata` opens such an archive, keeps it in its cache and
never closes it: the garbage collector does, at a random later test, which
then fails on the ``ResourceWarning``.

A package may import the ``importlib_metadata`` backport, whose finder takes
the place of Python's: the paths it gives in an archive are of a class of its
own (``zipp.Path``). :func:`as_backport` has Python's finder do so.
"""

from __future__ import annotations

import gc
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.metadata import Distribution, MetadataPathFinder, PathDistribution
from typing import Any

import pytest


@contextmanager
def zip_on_path(monkeypatch: pytest.MonkeyPatch, archive: str) -> Iterator[None]:
    """*archive* first on ``sys.path``; what was opened of it is closed at the
    end. ``type()``, not ``isinstance()``: a proxy among the objects would run
    code."""
    monkeypatch.syspath_prepend(archive)
    try:
        yield
    finally:
        for one in gc.get_objects():
            if issubclass(type(one), zipfile.ZipFile) and one.filename == archive:
                one.close()


class _BackportPath:
    """A :class:`zipfile.Path` that is no instance of it."""

    def __init__(self, path: Any) -> None:
        self._path = path

    def __getattr__(self, name: str) -> Any:
        return getattr(self._path, name)

    def __str__(self) -> str:
        # With no slash after the archive itself, as ``zipp`` writes it.
        return str(self._path) if self._path.at else str(self._path.root.filename)

    def joinpath(self, *other: Any) -> _BackportPath:
        """The path *other* below this one."""
        return _BackportPath(self._path.joinpath(*map(str, other)))

    __truediv__ = joinpath

    @property
    def parent(self) -> Any:
        """The folder this one is in; of the archive, that of the system."""
        return _BackportPath(self._path.parent) if self._path.at else self._path.parent

    def iterdir(self) -> Iterator[_BackportPath]:
        """What is in this folder."""
        return map(_BackportPath, self._path.iterdir())


def as_backport(monkeypatch: pytest.MonkeyPatch, *, on: bool = True) -> None:
    """Have Python's finder give the paths in an archive as the
    ``importlib_metadata`` backport does, if *on*; nothing changes where the
    backport itself is in use."""
    if not on:
        return
    real = MetadataPathFinder.find_distributions

    def find(*args: Any, **kwargs: Any) -> Iterator[Distribution]:
        for dist in real(*args, **kwargs):
            # What ``PathDistribution`` was made with; nothing public gives it.
            path = getattr(dist, "_path", None)
            if isinstance(path, zipfile.Path):
                wrapped: Any = _BackportPath(path)
                yield PathDistribution(wrapped)
            else:
                yield dist

    monkeypatch.setattr(MetadataPathFinder, "find_distributions", staticmethod(find))
