# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The name that a file of a Hugging Face repository is saved as.

See also: :mod:`pitloom.extract.remote._hub_files` (the download).
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath, PureWindowsPath
from typing import Final

from pitloom.core.internal_error import InternalError
from pitloom.core.quote_source import quote_source

__all__ = ["local_name"]

#: Characters of a file name that Windows allows in none.
_NOT_ON_WINDOWS: Final = re.compile(r'[<>:"|?*\x01-\x1f]')


def local_name(filename: str) -> str:
    """The name *filename* (a path in the repository) is saved as: its last
    part, which must be a plain name on every platform, each character that
    Windows allows in none (``:``, ``<``) written as ``_``.

    Raises:
        InternalError: That part is empty, ``.`` or ``..``, or holds a
            backslash or a drive (the readers name fixed files only).
    """
    name = PurePosixPath(filename).name
    if name in ("", ".", "..") or PureWindowsPath(name).name != name:
        raise InternalError(f"not a file name to save: {quote_source(filename)}")
    return _NOT_ON_WINDOWS.sub("_", name)
