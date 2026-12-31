# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Close the archives that Python's metadata finder opens.

``importlib.metadata`` opens a ZIP archive on ``sys.path`` and holds it in a
cache, never closed. The one that leaves the cache is finalised at a garbage
collection, in the middle of another test, which the ``ResourceWarning`` then
fails.
"""

from __future__ import annotations

import importlib.metadata
import sys
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any


@contextmanager
def finder_archives_closed() -> Iterator[list[zipfile.ZipFile]]:
    """Close, at the end, each archive the finder opens meanwhile: those given.
    The finder is Python's own or that of the ``importlib_metadata`` backport,
    which takes its place once imported.

    Nothing public leads to them: ``FastPath.zip_children`` opens one and keeps
    it as the owner of ``joinpath``."""
    modules: list[Any] = [importlib.metadata, sys.modules.get("importlib_metadata")]
    finders = [module.FastPath for module in modules if module is not None]
    reals = [finder.zip_children for finder in finders]
    opened: list[zipfile.ZipFile] = []

    def noting(real: Any) -> Any:
        def zip_children(self: Any) -> Any:
            found = real(self)
            opened.append(self.joinpath.__self__.root)
            return found

        return zip_children

    for finder, real in zip(finders, reals, strict=True):
        finder.zip_children = noting(real)
    try:
        yield opened
    finally:
        for finder, real in zip(finders, reals, strict=True):
            finder.zip_children = real
        for archive in opened:
            archive.close()
