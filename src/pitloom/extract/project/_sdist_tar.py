# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A tar archive whose headers are checked against what the archive holds,
as they are read: :class:`CheckedTarFile`.

A header can state more than the archive holds: a size of a sparse member
that is mostly holes, or an entry that applies to every later member. Each
step of the listing, and each member it gives, has a bound far above what a
build tool writes, so the work follows the size of the archive.

See also: :mod:`pitloom.extract.project._sdist_scan` (the user).
"""

from __future__ import annotations

import os
import tarfile
from types import TracebackType
from typing import IO, Any, Final, NoReturn, cast

from pitloom.core.archive_member_names import check_size, checked_name
from pitloom.core.archive_read_time import ReadTime
from pitloom.messages.files import Cap
from pitloom.messages.wheels import refuse_archive_over_cap

#: Most bytes, and most blocks (each read alone), of the headers of one
#: member: the ones before it (long names, extended headers) and its own. A
#: build tool writes at most four of them, each of a few hundred bytes; the
#: map of a sparse member of :data:`MAX_PARTS` parts takes about 65 blocks.
MAX_STEP_BYTES: Final = 128 * 1024
MAX_STEP_READS: Final = 128
#: Most parts between the holes of a sparse member, each looked for at each
#: read. No member of 88 sdists of PyPI is sparse.
MAX_PARTS: Final = 1300
#: Most entries, and characters, of the headers that apply to every later
#: member. ``git archive`` writes one, of a commit.
MAX_SHARED_ENTRIES: Final = 64
MAX_SHARED_CHARS: Final = 8 * 1024
#: Entries only one member can have, so none that applies to every later one.
_OWN_ENTRIES: Final = frozenset({"path", "linkpath", "size"})
_SPARSE_PREFIX: Final = "GNU.sparse."
#: Most bytes read, or passed over, at once, between two looks at the time.
_PIECE: Final = 1024 * 1024
#: Most bytes of holes of all sparse members, which are hashed as zeros:
#: under a second.
MAX_HOLE_BYTES: Final = 256 * 1024 * 1024


def _refuse(reason: str) -> NoReturn:
    raise tarfile.ReadError(reason)


class _StepReader:
    """*stream*, with what is read since the last :meth:`start` bounded until
    :meth:`stop`, and all of it in the archive's :attr:`time`."""

    def __init__(self, stream: IO[bytes], archive: str) -> None:
        self._stream = stream
        self._archive = archive
        self._bounded = False
        self._bytes = 0
        self._reads = 0
        #: The last bytes read.
        self.last = b""
        self.time = ReadTime(archive)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._stream, name)

    def start(self) -> None:
        """A step of the listing begins."""
        self._bounded, self._bytes, self._reads = True, 0, 0

    def stop(self) -> None:
        """It is over: a member's content is read without a bound."""
        self._bounded = False

    def read(self, size: int = -1, /) -> bytes:
        """As the stream's.

        Raises:
            pitloom.messages.CodedValueError: The step passes a bound
                (``over-cap``), or the reads their limit of time.
        """
        if self._bounded:
            self._reads += 1
            self._bytes += size
            if self._reads > MAX_STEP_READS:
                cap = Cap(MAX_STEP_READS, "block", "archive-member-headers")
                raise refuse_archive_over_cap(self._archive, cap)
            if self._bytes > MAX_STEP_BYTES:
                cap = Cap(MAX_STEP_BYTES, "byte", "archive-member-headers")
                raise refuse_archive_over_cap(self._archive, cap)
        pieces = []
        while size > 0 and (piece := self._piece(min(size, _PIECE))):
            pieces.append(piece)
            size -= len(piece)
        self.last = pieces[0] if len(pieces) == 1 else b"".join(pieces)
        return self.last

    def _piece(self, size: int) -> bytes:
        return self.time.counted(self._stream.read, size)

    def seek(self, offset: int, /) -> int:
        """Go to *offset* from the start: a compressed stream unpacks what it
        passes over."""
        at = self._stream.tell()
        if offset < at:  # from the start again
            at = self.time.counted(self._stream.seek, 0)
        while at < offset:
            before, at = at, min(offset, at + _PIECE)
            at = self.time.counted(self._stream.seek, at)
            if at <= before:  # the stream ends here
                break
        return at


def _hole_bytes(member: tarfile.TarInfo, room: int) -> int:
    """How many bytes of the regular file *member* are holes; 0 for one that
    is not sparse, whose empty parts (an old header's unused places) are
    dropped. *room* is how many bytes the archive has for its content.

    Raises:
        tarfile.ReadError: It states a size, or parts, that do not fit.
    """
    stated = cast("list[tuple[int, int]] | None", member.sparse)
    parts = [(0, member.size)] if stated is None else [p for p in stated if p[1]]
    if stated is not None:
        cast("Any", member).sparse = parts
    end = held = 0
    for start, length in parts:
        if start < end or length < 0:
            _refuse("parts of a member out of order")
        end = start + length
        held += length
    if end > member.size or held > room:
        _refuse("member larger than its room in the archive")
    return member.size - held


class CheckedTarFile(tarfile.TarFile):
    """A :class:`tarfile.TarFile` to read, whose :meth:`next`, by which every
    listing goes, refuses a header past a bound of this module or
    :func:`~pitloom.core.archive_member_names.checked_name`'s (``over-cap``),
    and one that states what cannot be (:class:`tarfile.ReadError`)."""

    #: Whether the block after the last member is the one of zeros that ends a
    #: tar; known once the members are listed.
    has_end = True
    _hole_total = 0
    _member_count = 0

    def next(self) -> tarfile.TarInfo | None:
        """The next member, checked.

        Raises:
            tarfile.ReadError: A header is cut short, states what the archive
                does not hold, or one path or size for every later member.
            pitloom.messages.CodedValueError: A bound is passed
                (``over-cap``).
        """
        if getattr(self, "firstmember", None) is not None:
            return super().next()  # read, and checked, when it was opened
        if not isinstance(self.fileobj, _StepReader):
            stream = cast("IO[bytes]", self.fileobj)
            self.fileobj = cast("Any", _StepReader(stream, self._archive()))
        reader = cast("_StepReader", self.fileobj)
        begin = self.offset
        reader.start()
        try:
            member = super().next()
        except IndexError:  # the continuation of a sparse header
            _refuse("header cut short")
        finally:
            reader.stop()
        if member is not None:
            self._check_member(member, begin)
        elif reader.last != bytes(tarfile.BLOCKSIZE):
            self.has_end = False  # tarfile stops at any other block too
        return member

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
            pitloom.messages.CodedValueError: Its reads were over their limit of
                time (``over-cap``), and nothing else was raised.
        """
        super().__exit__(type, value, traceback)
        if value is None and isinstance(self.fileobj, _StepReader):
            self.fileobj.time.check()

    def _archive(self) -> str:
        """The archive's file name, for a line."""
        return os.path.basename(str(self.name or ""))

    def _check_member(self, member: tarfile.TarInfo, begin: int) -> None:
        """Refuse *member*, whose headers begin at *begin*, past a bound."""
        archive, shared = self._archive(), self.pax_headers
        if len(shared) > MAX_SHARED_ENTRIES:
            cap = Cap(MAX_SHARED_ENTRIES, "entry", "archive-shared-headers")
            raise refuse_archive_over_cap(archive, cap)
        if sum(len(k) + len(v) for k, v in shared.items()) > MAX_SHARED_CHARS:
            cap = Cap(MAX_SHARED_CHARS, "character", "archive-shared-headers")
            raise refuse_archive_over_cap(archive, cap)
        if any(k in _OWN_ENTRIES or k.startswith(_SPARSE_PREFIX) for k in shared):
            _refuse("header of one member for every member")
        checked_name(member.name, archive)
        checked_name(member.linkname, archive)
        if self.offset <= begin or self.offset < cast("Any", self.fileobj).tell():
            _refuse("member ends before its headers do")
        if member.isreg():
            self._hole_total += _hole_bytes(member, self.offset - member.offset_data)
            if len(member.sparse or ()) > MAX_PARTS:
                cap = Cap(MAX_PARTS, "part", "archive-member-parts")
                raise refuse_archive_over_cap(archive, cap)
            if self._hole_total > MAX_HOLE_BYTES:
                cap = Cap(MAX_HOLE_BYTES, "byte", "archive-member-holes")
                raise refuse_archive_over_cap(archive, cap)
        # What precedes the next header: read to get there, whatever it is of.
        self._member_count += 1
        check_size(self._member_count, self.offset + self._hole_total, archive)
