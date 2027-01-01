# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2027-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read a file that describes a project (``setup.py``), up to a size cap.

See also: :mod:`pitloom.core.given_file` (a file the user names) and
:mod:`pitloom.extract.project._sdist_scan` (the same files in an sdist, under
the same cap).
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from pitloom.core.path_confine import open_nonblocking
from pitloom.messages import CodedValueError
from pitloom.messages.files import METADATA_USE, OVER_CAP, SOURCE_LINE, Cap

__all__ = ["PROJECT_FILE_MAX_BYTES", "read_project_file"]

#: Largest project file read into memory, on disk or in an sdist. Real ones
#: are a few KiB, the largest seen under 100 KiB.
PROJECT_FILE_MAX_BYTES: Final = 1024 * 1024


def read_project_file(path: Path, *, use: str = METADATA_USE) -> bytes:
    """The bytes of the project file *path*, read *use* (one of
    :data:`~pitloom.messages._field_tables.READ_USES`): at most one more than
    :data:`PROJECT_FILE_MAX_BYTES` is read, whatever size the system states.

    Raises:
        pitloom.messages.CodedValueError: It is larger (``over-cap``).
        OSError: It cannot be read; left for the caller to say.
    """
    with open(path, "rb", opener=open_nonblocking) as handle:
        raw = handle.read(PROJECT_FILE_MAX_BYTES + 1)
    if len(raw) > PROJECT_FILE_MAX_BYTES:
        cap = Cap(PROJECT_FILE_MAX_BYTES, "byte", "project-file")
        raise CodedValueError(
            OVER_CAP, line=SOURCE_LINE, file=path, use=use, **cap.reason_values()
        )
    return raw
