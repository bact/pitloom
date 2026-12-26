# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ZIP archive on ``sys.path`` for the length of a test.

:mod:`importlib.metadata` opens such an archive, keeps it in its cache and
never closes it: the garbage collector does, at a random later test, which
then fails on the ``ResourceWarning``.
"""

from __future__ import annotations

import gc
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager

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
