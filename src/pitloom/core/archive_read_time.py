# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The limit on the processor time that reading one opened archive, a wheel or
an sdist, takes: :class:`ReadTime`.

Processor time, so waiting for a disk, a network or another program is not
counted; nor is a drive that does not answer stopped by it. A read is measured
by the thread that makes it, whichever opened the archive.

See also: :mod:`pitloom.core.archive_zip` and
:mod:`pitloom.extract.project._sdist_tar` (the archives, which read a piece at a
time), :mod:`pitloom.core.archive_member_names` (the caps on their size).
"""

from __future__ import annotations

from collections.abc import Callable
from time import thread_time
from typing import Final, TypeVar

from pitloom.core.internal_error import reraise_internal
from pitloom.messages.wheels import refuse_archive_over_time

__all__ = ["ARCHIVE_READ_SECONDS", "ReadTime"]

T = TypeVar("T")

#: Most seconds of processor time of the reads of one opened archive.
ARCHIVE_READ_SECONDS: Final = 120


class ReadTime:
    """The processor time that the reads of one opened *archive* took."""

    def __init__(self, archive: str) -> None:
        self._archive = archive
        self._spent = 0.0

    def counted(self, read: Callable[[int], T], amount: int) -> T:
        """What *read* of *amount* gives, its time counted. An interrupt
        (Ctrl-C) leaves it as it is, whatever the time.

        Raises:
            pitloom.messages.CodedValueError: The reads are over the limit
                (``over-cap``).
        """
        self.check()
        started = thread_time()
        try:
            given = read(amount)
        except Exception as exc:  # pylint: disable=broad-exception-caught
            reraise_internal(exc)
            self._count(started)  # the refusal says more than a failed read
            raise
        self._count(started)
        return given

    def _count(self, started: float) -> None:
        self._spent += thread_time() - started
        self.check()

    def check(self) -> None:
        """Refuse the archive once its reads are over the limit: also where
        what read a member took the refusal for a failure of that member.

        Raises:
            pitloom.messages.CodedValueError: They are (``over-cap``).
        """
        if self._spent > ARCHIVE_READ_SECONDS:
            raise refuse_archive_over_time(self._archive, ARCHIVE_READ_SECONDS)
