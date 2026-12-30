# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one ``WARNING:`` of an installed package whose metadata file cannot be
used (``installed-metadata-unusable/package``), or whose folder is named for
another (``installed-metadata-unusable/name``).

See also: :mod:`pitloom.messages._installed_package` (the entry) and
:mod:`pitloom.messages.metadata` (the public names).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Sequence

from pitloom.core.internal_error import InternalError
from pitloom.messages._emit import emit
from pitloom.messages._installed_package import (
    DEPENDENCY_NO_VERSION_LINE,
    DEPENDENCY_RECORD_LINE,
    DEPENDENCY_VERSION_ONLY_LINE,
    INSTALLED_METADATA_AMBIGUOUS_PACKAGE,
    INSTALLED_METADATA_UNUSABLE_NAME,
    INSTALLED_METADATA_UNUSABLE_PACKAGE,
    METADATA_REFUSED,
    MISNAMED_LISTED_LINE,
    MISNAMED_NOTHING_LINE,
    MISNAMED_VERSION_LINE,
    OTHER_COPY_LINE,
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
    """The ``WARNING:`` on *log* that the system refused to open the
    ``RECORD`` *file* of an installed dependency, so that its
    licence files are not found."""
    emit(
        log,
        INSTALLED_METADATA_UNUSABLE_PACKAGE,
        logging.WARNING,
        line=DEPENDENCY_RECORD_LINE,
        file=file,
        why=METADATA_REFUSED,
    )


def warn_other_copy(
    log: logging.Logger,
    *,
    file: str | os.PathLike[str],
    package: str,
    described: tuple[str, str],
) -> None:
    """The ``WARNING:`` on *log* that the metadata *file* is of another
    installed copy of *package* than the one *described*: its folder, and the
    directory that is in."""
    entry, folder = described
    emit(
        log,
        INSTALLED_METADATA_AMBIGUOUS_PACKAGE,
        logging.WARNING,
        line=OTHER_COPY_LINE,
        file=file,
        package=package,
        entry=entry,
        dir=folder,
    )


def warn_misnamed_dependency(
    log: logging.Logger,
    *,
    folder: str,
    in_folder: str,
    in_metadata: str,
    packages: Sequence[str],
    version_taken: bool,
) -> None:
    """The ``WARNING:`` on *log* that the installed *folder* is named for one
    package (*in_folder*, with its version) and its metadata states another
    (*in_metadata*), and whether the dependencies *packages*, which one of the
    two names fits, take the version."""
    emit(
        log,
        INSTALLED_METADATA_UNUSABLE_NAME,
        logging.WARNING,
        line=MISNAMED_VERSION_LINE if version_taken else MISNAMED_NOTHING_LINE,
        dir=folder,
        in_folder=in_folder,
        in_metadata=in_metadata,
        package=" and ".join(packages),
    )


def warn_misnamed_listed(
    log: logging.Logger, *, folder: str, in_folder: str, in_metadata: str
) -> None:
    """The same of a *folder* in the environment ``loom env`` describes."""
    emit(
        log,
        INSTALLED_METADATA_UNUSABLE_NAME,
        logging.WARNING,
        line=MISNAMED_LISTED_LINE,
        dir=folder,
        in_folder=in_folder,
        in_metadata=in_metadata,
    )
