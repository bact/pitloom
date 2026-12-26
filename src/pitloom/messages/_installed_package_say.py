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
    INSTALLED_METADATA_UNUSABLE_PACKAGE,
    PACKAGE_LEFT_OUT_LINE,
    PACKAGE_PROBLEMS,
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
