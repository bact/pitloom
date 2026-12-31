# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Raising ``sdist-unreadable``.

See also: :mod:`pitloom.messages._sdists` (the entry and its lines).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pitloom.messages._emit import CodedValueError
from pitloom.messages._sdists import (
    SDIST_MEMBER_LINE,
    SDIST_UNOPENABLE_LINE,
    SDIST_UNREADABLE,
)

if TYPE_CHECKING:
    import os


def refuse_unreadable_sdist(
    archive: str | os.PathLike[str], exc: BaseException, member: str | None = None
) -> CodedValueError:
    """*archive* could not be opened or listed, or its *member* read: *exc*,
    named by its type only (``sdist-unreadable``)."""
    if member is None:
        return CodedValueError(
            SDIST_UNREADABLE,
            line=SDIST_UNOPENABLE_LINE,
            archive=archive,
            exception_type=exc,
        )
    return CodedValueError(
        SDIST_UNREADABLE,
        line=SDIST_MEMBER_LINE,
        archive=archive,
        member=member,
        exception_type=exc,
    )
