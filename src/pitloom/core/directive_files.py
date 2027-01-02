# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The files setuptools reads into the values of a ``setup.cfg`` or a
``pyproject.toml`` as it applies one (``file:``, ``{file = ...}``): it holds the
text of each, as often as it is named. Before it does, their sizes are added up.

See also: :mod:`pitloom.core._models_wheel_setuptools_clone` (the user) and
:mod:`pitloom.core.setup_cfg_length` (the values themselves).
"""

from __future__ import annotations

import logging
import os
import stat
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any, Final

from pitloom.core.discovery_limit import NOT_READ, FileListNotReadError
from pitloom.core.internal_error import reraise_internal
from pitloom.messages.files import OVER_CAP, Cap, warn_over_cap

__all__ = ["DIRECTIVE_FILES_BYTES", "cfg_files", "pyproject_files", "refuse_large"]

#: The most bytes that the files of one configuration may have together.
DIRECTIVE_FILES_BYTES: Final = 16 * 1024 * 1024
#: What ``setup.cfg`` writes before the files a value is read from.
_DIRECTIVE: Final = "file:"


def cfg_files(value: str) -> list[str]:
    """The files that the ``setup.cfg`` *value* is read from, as setuptools
    splits them."""
    if not value.startswith(_DIRECTIVE):
        return []
    return [name.strip() for name in value[len(_DIRECTIVE) :].split(",")]


def _table(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def pyproject_files(data: dict[str, Any]) -> Iterator[str]:
    """The files that the values of a ``pyproject.toml``, *data*, are read from:
    those of ``[tool.setuptools.dynamic]``, the readme and the licence."""
    project = _table(data.get("project"))
    setuptools = _table(_table(data.get("tool")).get("setuptools"))
    dynamic = _table(setuptools.get("dynamic"))
    readme = project.get("readme")
    places = [
        {"file": readme} if isinstance(readme, str) else readme,
        project.get("license"),
        *dynamic.values(),
        *_table(dynamic.get("optional-dependencies")).values(),
    ]
    for place in places:
        files = _table(place).get("file")
        for name in [files] if isinstance(files, str) else files or ():
            if isinstance(name, str):
                yield name


def _size(path: str) -> int:
    """The bytes of the regular file *path*; 0 for what setuptools passes over."""
    try:
        found = os.stat(path)
    except (OSError, ValueError) as exc:
        reraise_internal(exc)
        return 0
    return found.st_size if stat.S_ISREG(found.st_mode) else 0


def refuse_large(log: logging.Logger, config: Path, files: Iterable[str]) -> None:
    """Before setuptools reads the *files* that *config* names, each from its
    folder and as often as it is named.

    Raises:
        pitloom.core.discovery_limit.FileListNotReadError: Together they are over
            :data:`DIRECTIVE_FILES_BYTES`, as an ``over-cap`` ``WARNING:`` said.
    """
    total = sum(
        _size(os.path.join(config.parent, name)) * times
        for name, times in Counter(files).items()
    )
    if total > DIRECTIVE_FILES_BYTES:
        cap = Cap(DIRECTIVE_FILES_BYTES, "byte", "file-directive-total")
        warn_over_cap(log, cap, str(config), NOT_READ)
        raise FileListNotReadError(cap.note, pitloom_code=OVER_CAP.code)
