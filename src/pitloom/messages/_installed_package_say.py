# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one ``WARNING:`` of an installed package whose metadata file cannot be
used (``installed-metadata-unusable/package``).

See also: :mod:`pitloom.messages._installed_package` (the entry) and
:mod:`pitloom.messages.metadata` (the public names).
"""

from __future__ import annotations

import logging
import os

from pitloom.core.internal_error import InternalError
from pitloom.logging_config import once_path
from pitloom.messages._emit import emit
from pitloom.messages._installed_package import (
    DEPENDENCY_NO_VERSION_LINE,
    DEPENDENCY_RECORD_LINE,
    DEPENDENCY_VERSION_ONLY_LINE,
    INSTALLED_METADATA_UNUSABLE_PACKAGE,
    METADATA_REFUSED,
    PACKAGE_LEFT_OUT_LINE,
    PACKAGE_PROBLEMS,
    UNREAD_PROBLEMS,
)


def warn_package_left_out(
    log: logging.Logger, *, file: str | os.PathLike[str], problem: str
) -> None:
    """The ``WARNING:`` on *log* that the installed package of the metadata
    *file* is not in ``pipdeptree``'s list, for *problem*, one of
    :data:`~PACKAGE_PROBLEMS`.

    Raises:
        pitloom.core.internal_error.InternalError: *problem* is not one.
    """
    if problem not in PACKAGE_PROBLEMS:
        raise InternalError(f"not a package metadata problem: {problem!r}")
    emit(
        log,
        INSTALLED_METADATA_UNUSABLE_PACKAGE,
        logging.WARNING,
        line=PACKAGE_LEFT_OUT_LINE,
        file=file,
        why=problem,
    )


def warn_dependency_metadata_unread(
    log: logging.Logger,
    *,
    file: str | os.PathLike[str],
    problem: str,
    version_known: bool,
) -> None:
    """The ``WARNING:`` on *log* that the metadata *file* of an installed
    dependency was not read, for *problem*, one of :data:`~UNREAD_PROBLEMS`:
    the SBOM has it without a version, or (*version_known*: a pin or the lock
    gives that) without what else the file states.

    Raises:
        pitloom.core.internal_error.InternalError: *problem* is not one.
    """
    if problem not in UNREAD_PROBLEMS:
        raise InternalError(f"not a dependency metadata problem: {problem!r}")
    emit(
        log,
        INSTALLED_METADATA_UNUSABLE_PACKAGE,
        logging.WARNING,
        line=DEPENDENCY_VERSION_ONLY_LINE
        if version_known
        else DEPENDENCY_NO_VERSION_LINE,
        file=file,
        why=problem,
    )


def warn_dependency_record_refused(
    log: logging.Logger, *, file: str | os.PathLike[str]
) -> None:
    """The ``WARNING:`` on *log*, once per *file* and process, that the
    system refused to open the ``RECORD`` *file* of an installed dependency,
    so that its licence files are not found."""
    emit(
        log,
        INSTALLED_METADATA_UNUSABLE_PACKAGE,
        logging.WARNING,
        line=DEPENDENCY_RECORD_LINE,
        once=f"record-refused:{once_path(file)}",
        file=file,
        why=METADATA_REFUSED,
    )
