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
from pitloom.messages._emit import emit
from pitloom.messages._installed_package import (
    DEPENDENCY_NO_VERSION_LINE,
    DEPENDENCY_RECORD_LINE,
    DEPENDENCY_VERSION_ONLY_LINE,
    INSTALLED_METADATA_AMBIGUOUS_PACKAGE,
    INSTALLED_METADATA_UNUSABLE_PACKAGE,
    METADATA_REFUSED,
    OTHER_COPY_LINE,
    PACKAGE_LEFT_OUT_LINE,
    PACKAGE_PROBLEMS,
    UNREAD_PROBLEMS,
)
from pitloom.messages._metadata_dynamic import (
    DEPENDENCY_OTHER_NAME_LINE,
    INSTALLED_METADATA_UNUSABLE,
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


def warn_dependency_metadata_other_name(
    log: logging.Logger, *, folder: str, package: str, stated: str
) -> None:
    """The ``WARNING:`` on *log* that the metadata installed in *folder* for
    the dependency *package* is ignored, as the name it states, *stated*, is
    another package's (``installed-metadata-unusable``)."""
    emit(
        log,
        INSTALLED_METADATA_UNUSABLE,
        logging.WARNING,
        line=DEPENDENCY_OTHER_NAME_LINE,
        dir=folder,
        package=package,
        name=stated,
    )
