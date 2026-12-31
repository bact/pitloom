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
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any


@contextmanager
def finder_archives_closed() -> Iterator[list[zipfile.ZipFile]]:
    """Close, at the end, each archive the finder opens meanwhile: those given.

    Nothing public leads to them: ``FastPath.zip_children`` opens one and keeps
    it as the owner of ``joinpath``."""
    module: Any = importlib.metadata
    finder = module.FastPath
    real = finder.zip_children
    opened: list[zipfile.ZipFile] = []

    def zip_children(self: Any) -> Any:
        found = real(self)
        opened.append(self.joinpath.__self__.root)
        return found

    finder.zip_children = zip_children
    try:
        yield opened
    finally:
        finder.zip_children = real
        for archive in opened:
            archive.close()
