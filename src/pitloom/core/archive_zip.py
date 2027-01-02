# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A wheel or a ``.zip`` sdist to read, whose index is bounded before it is
loaded, and whose members are read within a limit of time:
:class:`ArchiveZipFile`.

:mod:`zipfile` loads the whole index as it opens an archive. What it reads
then is checked as it reads it, so the bound holds for the index it loads,
whatever the archive's end record says of it.

See also: :mod:`pitloom.core.archive_member_names` (the caps),
:mod:`pitloom.core.archive_read_time` (the time),
:mod:`pitloom.core.bounded_zip` (the reading of the members),
:mod:`pitloom.extract.ai_model.archive_member` (a model's ZIP, which has caps
of its own).
"""

from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path
from types import TracebackType
from typing import IO, Any, Final, Literal, cast

from pitloom.core.archive_member_names import check_index, check_size
from pitloom.core.archive_read_time import ReadTime
from pitloom.core.bounded_zip import BoundedZipFile

__all__ = ["ArchiveZipFile"]

#: Most bytes of a member read at once, between two looks at the time.
_PIECE: Final = 64 * 1024
#: What starts the entry of each member in the index.
_ENTRY_SIGNATURE: Final = b"PK\x01\x02"
#: More bytes than are read to find the index: a comment of the longest, and
#: the records around it, twice.
_AROUND_INDEX: Final = 2 * 66 * 1024


# pylint: disable-next=too-few-public-methods
class _IndexReader:
    """*stream*, an archive named *archive*, while its index is loaded: in one
    read, or in several, which are bounded together."""

    def __init__(self, stream: IO[bytes], archive: str) -> None:
        self._stream = stream
        self._archive = archive
        self._bytes = 0

    def __getattr__(self, name: str) -> Any:
        return getattr(self._stream, name)

    def read(self, size: int = -1, /) -> bytes:
        """As the stream's.

        Raises:
            pitloom.messages.CodedValueError: The index is over a cap
                (``over-cap``).
        """
        if size < 0:  # to the end, as Python 3.10 looks for the end record
            here = self._stream.tell()
            size = self._stream.seek(0, os.SEEK_END) - here
            self._stream.seek(here)
        self._bytes += size
        check_index(max(size, self._bytes - _AROUND_INDEX), self._archive)
        data = self._stream.read(size)
        check_size(data.count(_ENTRY_SIGNATURE), 0, self._archive)
        return data


class _TimedMember(io.RawIOBase):
    """*stream*, an open member of an archive, read a piece at a time, each in
    the archive's *time*. It goes forward only."""

    def __init__(self, stream: IO[bytes], time: ReadTime) -> None:
        super().__init__()
        self._stream = stream
        self._time = time

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: Any, /) -> int:
        """Up to a piece of the content.

        Raises:
            pitloom.messages.CodedValueError: The archive is over the limit on
                the time its reads take (``over-cap``).
        """
        data = self._time.counted(self._stream.read, min(len(buffer), _PIECE))
        buffer[: len(data)] = data
        return len(data)

    def close(self) -> None:
        self._stream.close()
        super().close()


class ArchiveZipFile(BoundedZipFile):
    """The wheel or ``.zip`` sdist at *path*, open to read. *name* is its file
    name for a refusal, by default that of *path*.

    Raises:
        pitloom.messages.CodedValueError: Its index, or the number of members
            there, is over a cap (``over-cap``). So is the processor time of its
            reads, at a read or at the end of the ``with`` block.
        zipfile.BadZipFile: It is not a ZIP archive.
        OSError: The system refuses to open or read it.
    """

    #: The file itself, which :class:`zipfile.ZipFile` leaves open when it is
    #: given one.
    _opened: IO[bytes] | None = None

    def __init__(self, path: Path, *, name: str | None = None) -> None:
        # Closed by close(), or here when the archive is refused.
        # pylint: disable-next=consider-using-with
        file = open(os.fspath(path), "rb")
        name = path.name if name is None else name
        self._time = ReadTime(name)
        try:
            reader = _IndexReader(file, name)
            super().__init__(cast("IO[bytes]", reader), "r")
        except BaseException:
            file.close()
            raise
        self._opened = file
        self.fp = file  # the members are read without the bounds of the index

    # The names of the base class's.
    # pylint: disable-next=redefined-builtin
    def __exit__(
        self,
        type: type[BaseException] | None,
        value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close it.

        Raises:
            pitloom.messages.CodedValueError: As at a read, when nothing else
                was raised.
        """
        super().__exit__(type, value, traceback)
        if value is None:
            self._time.check()

    def open(
        self,
        name: str | zipfile.ZipInfo,
        mode: Literal["r", "w"] = "r",
        pwd: bytes | None = None,
        *,
        force_zip64: bool = False,
    ) -> IO[bytes]:
        """As :meth:`zipfile.ZipFile.open`, to read; the member goes forward
        only."""
        opened = super().open(name, mode, pwd, force_zip64=force_zip64)
        return io.BufferedReader(_TimedMember(opened, self._time), _PIECE)

    def close(self) -> None:
        """Close the archive and its file."""
        super().close()
        if self._opened is not None:
            self._opened.close()
