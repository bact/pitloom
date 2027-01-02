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

import io
import logging
from pathlib import Path
from typing import Final, NoReturn

from pitloom._toml_io import load_toml_bytes
from pitloom.core.discovery_limit import NOT_READ, FileListNotReadError, first_in_run
from pitloom.logging_config import once_path
from pitloom.messages import CodedValueError, code_of
from pitloom.messages.files import (
    METADATA_USE,
    OVER_CAP,
    SOURCE_LINE,
    Cap,
    warn_over_cap,
)
from pitloom.messages.metadata import relay_coded_warning

__all__ = [
    "PROJECT_FILE_MAX_BYTES",
    "project_file_cap",
    "read_project_file",
    "read_project_text",
    "read_project_toml",
    "refuse_file_list",
    "say_over_cap",
    "within_cap",
]

log = logging.getLogger(__name__)

#: Largest project file read into memory, on disk or in an sdist. Real ones
#: are a few KiB, the largest seen under 100 KiB.
PROJECT_FILE_MAX_BYTES: Final = 1024 * 1024


def project_file_cap() -> Cap:
    """:data:`PROJECT_FILE_MAX_BYTES` as an ``over-cap`` line names it."""
    return Cap(PROJECT_FILE_MAX_BYTES, "byte", "project-file")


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
    return within_cap(raw, path, use=use)


def within_cap(raw: bytes, path: Path, *, use: str = METADATA_USE) -> bytes:
    """*raw*, read from the project file *path*, unless it is over the cap:
    raises as :func:`read_project_file`."""
    if len(raw) > PROJECT_FILE_MAX_BYTES:
        raise CodedValueError(
            OVER_CAP,
            line=SOURCE_LINE,
            file=path,
            use=use,
            **project_file_cap().reason_values(),
        )
    return raw


def read_project_text(path: Path, *, use: str = METADATA_USE) -> str:
    """:func:`read_project_file` as strict UTF-8 text, each line end a
    ``\\n``, as a file opened as text gives it. Raises also
    ``UnicodeDecodeError``."""
    raw = io.BytesIO(read_project_file(path, use=use))
    return io.TextIOWrapper(raw, encoding="utf-8").read()


def read_project_toml(path: Path, *, use: str = METADATA_USE) -> dict[str, object]:
    """:func:`read_project_file` parsed as TOML. Raises also what
    :func:`pitloom._toml_io.load_toml_bytes` does."""
    return load_toml_bytes(read_project_file(path, use=use))


def say_over_cap(exc: BaseException, path: Path, *, use: str = METADATA_USE) -> bool:
    """Whether *exc*, of reading *path* *use*, is an ``over-cap`` error, of
    :func:`read_project_file` or of what such a file holds, then said as a
    ``WARNING:``, once in a run for a use of a file, however its path is
    written. For a read that goes on without the file: another source may then
    give a field a different value, so it is said also where other failures
    are not."""
    if code_of(exc) != OVER_CAP.code:
        return False
    if first_in_run(say_over_cap, once_path(path), use):
        relay_coded_warning(log, exc, quiet=False)
    return True


def refuse_file_list(path: Path) -> NoReturn:
    """Raise where the project file *path*, over its cap, says
    which files the project has, after an ``over-cap`` ``WARNING:``, once for
    a file in a run: a list by another rule would pass for the project's.

    Raises:
        pitloom.core.discovery_limit.FileListNotReadError: Always.
    """
    cap = project_file_cap()
    if first_in_run(refuse_file_list, once_path(path)):
        warn_over_cap(log, cap, str(path), NOT_READ)
    raise FileListNotReadError(cap.note, pitloom_code=OVER_CAP.code) from None
