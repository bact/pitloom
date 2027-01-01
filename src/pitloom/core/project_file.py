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

import logging
from pathlib import Path
from typing import Final

from pitloom.core.discovery_limit import first_in_run
from pitloom.messages import CodedValueError, code_of
from pitloom.messages.files import METADATA_USE, OVER_CAP, SOURCE_LINE, Cap
from pitloom.messages.metadata import relay_coded_warning

__all__ = ["PROJECT_FILE_MAX_BYTES", "read_project_file", "say_over_cap"]

log = logging.getLogger(__name__)

#: Largest project file read into memory, on disk or in an sdist. Real ones
#: are a few KiB, the largest seen under 100 KiB.
PROJECT_FILE_MAX_BYTES: Final = 1024 * 1024


def read_project_file(path: Path, *, use: str = METADATA_USE) -> bytes:
    """The bytes of the regular file *path*, read *use* (one of
    :data:`~pitloom.messages._field_tables.READ_USES`): at most one more than
    :data:`PROJECT_FILE_MAX_BYTES` is read, whatever size the system states.

    Raises:
        pitloom.messages.CodedValueError: It is larger (``over-cap``).
        OSError: It cannot be read; left for the caller to say.
    """
    with path.open("rb") as handle:
        raw = handle.read(PROJECT_FILE_MAX_BYTES + 1)
    if len(raw) > PROJECT_FILE_MAX_BYTES:
        cap = Cap(PROJECT_FILE_MAX_BYTES, "byte", "project-file")
        raise CodedValueError(
            OVER_CAP, line=SOURCE_LINE, file=path, use=use, **cap.reason_values()
        )
    return raw


def say_over_cap(exc: BaseException) -> bool:
    """Whether *exc* is the ``over-cap`` error of :func:`read_project_file`,
    then said as a ``WARNING:``, once for a file and use in a run. For a read
    that goes on without the file: another source may then give a field a
    different value, so it is said also where other failures are not."""
    if code_of(exc) != OVER_CAP.code:
        return False
    if first_in_run(say_over_cap, str(exc)):
        relay_coded_warning(log, exc, quiet=False)
    return True
