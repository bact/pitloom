# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether the system lets Pitloom read the project directory or sdist
archive the user named (:func:`refuse_unreadable_project`), asked before
:meth:`pathlib.Path.exists` answers for a file in it: that raises an uncoded
error for one the system refuses (Python 3.10 to 3.13), or says it is not
there (3.14).

See also: :mod:`pitloom.extract.project.reader` (the read) and
:mod:`pitloom.core.given_file` (one file).
"""

from __future__ import annotations

import os
from pathlib import Path

from pitloom.core.given_file import require_readable
from pitloom.core.given_path import given_spelling
from pitloom.core.path_probe import stat_if_present
from pitloom.core.project import is_sdist_archive
from pitloom.core.project_markers import PROJECT_MARKERS
from pitloom.messages import (
    CodedFileNotFoundError,
    CodedOSError,
    CodedValueError,
    recoded,
)
from pitloom.messages.files import (
    DISCOVERY_USE,
    INPUT_USE,
    SBOM_USE,
    dir_unlistable_os_error,
    file_unreadable_os_error,
)
from pitloom.messages.metadata import METADATA_USE
from pitloom.messages.targets import (
    INPUT_NOT_FOUND,
    INPUT_NOT_PROJECT_LINE,
    input_exists,
    input_not_found,
)

__all__ = ["refuse_other_file", "refuse_unreadable_project"]


def refuse_other_file(
    project_path: Path, *, shown: str | os.PathLike[str] | None = None
) -> None:
    """Refuse *project_path* (named *shown*, default itself) when it is no
    directory and no sdist: a file that is no project, whether or not it opens.

    Raises:
        pitloom.messages.CodedFileNotFoundError: ``input-not-found``.
    """
    if os.path.isdir(project_path) or is_sdist_archive(project_path):
        return
    named = given_spelling(project_path if shown is None else shown)
    if not input_exists(project_path, shown=named):  # gone since it was seen
        raise input_not_found("project path", named)
    raise CodedFileNotFoundError(
        INPUT_NOT_FOUND, line=INPUT_NOT_PROJECT_LINE, input="project path", path=named
    )


def refuse_unreadable_project(
    project_path: Path, *, shown: str | os.PathLike[str] | None = None
) -> None:
    """Refuse *project_path* (named *shown*, default itself) when it is no
    project directory or sdist (:func:`refuse_other_file`), or when the system
    will not let Pitloom read it: an sdist that does not open, a
    directory whose project files cannot be looked at, said as the directory
    where it cannot be listed either, or whose first project file does not open.

    Raises:
        pitloom.messages.CodedFileNotFoundError: Neither a directory nor an
            sdist (``input-not-found``).
        pitloom.messages.CodedOSError: ``file-unreadable`` or
            ``dir-unlistable``.
        pitloom.messages.CodedValueError: The project file does not open
            (``file-unreadable``).
    """
    refuse_other_file(project_path, shown=shown)
    named = given_spelling(project_path if shown is None else shown)
    if not os.path.isdir(project_path):
        require_readable(project_path, use=SBOM_USE, shown=named)
        return
    for marker in PROJECT_MARKERS:
        try:
            present = stat_if_present(project_path / marker) is not None
        except OSError as exc:
            _refuse_listing(project_path, named)
            raise file_unreadable_os_error(
                exc, file=os.path.join(named, marker), use=INPUT_USE
            ) from exc
        if present:  # the one without which the project cannot be read
            _refuse_marker(project_path / marker, os.path.join(named, marker))
            return


def _refuse_marker(path: Path, named: str) -> None:
    """Refuse the project file *path* (named *named*) when it does not open:
    a :class:`ValueError`, as its reader raises.

    Raises:
        pitloom.messages.CodedValueError: ``file-unreadable``.
    """
    try:
        require_readable(path, use=METADATA_USE, shown=named)
    except CodedOSError as exc:
        raise recoded(CodedValueError, exc) from exc


def _refuse_listing(directory: Path, named: str | os.PathLike[str]) -> None:
    """Refuse *directory* (named *named*) when it cannot be listed.

    Raises:
        pitloom.messages.CodedOSError: ``dir-unlistable``.
    """
    try:
        with os.scandir(directory):
            return
    except OSError as exc:
        raise dir_unlistable_os_error(exc, directory=named, use=DISCOVERY_USE) from exc
