# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ZIP archive to read, whose members are unpacked a piece at a time.

:mod:`zipfile` unpacks a whole piece of a bzip2, LZMA or Zstandard member at
once on some versions of Python; a stored or deflated one it bounds itself.
Here each is read a piece at a time, up to the size the index states.

See also: :mod:`pitloom.core.archive_member_names` (the cap on the sizes the
index states).
"""

from __future__ import annotations

import bz2
import copy
import importlib
import io
import lzma
import zipfile
import zlib
from typing import IO, Any, Final, Literal, NoReturn, cast

__all__ = ["BoundedZipFile"]

#: Most bytes of a member unpacked, and read packed, at once.
_PIECE: Final = 64 * 1024
#: The compressions a whole piece of which is unpacked at once; Zstandard is
#: read from Python 3.14.
_UNBOUNDED: Final = (
    zipfile.ZIP_BZIP2,
    zipfile.ZIP_LZMA,
    getattr(zipfile, "ZIP_ZSTANDARD", None),
)
#: The size of an LZMA stream that states none.
_NO_SIZE: Final = b"\xff" * 8
#: What precedes the LZMA properties of a member: a version and their length.
_LZMA_HEAD: Final = 4


def _damaged(reason: str) -> NoReturn:
    """Stop the read, as :mod:`zipfile` does for a member it cannot read."""
    raise zipfile.BadZipFile(reason)


def _lzma_head(packed: IO[bytes]) -> bytes:
    """The start of a member's LZMA stream, as that of an ``.lzma`` file;
    ``b""`` for one cut short."""
    head = packed.read(_LZMA_HEAD)
    properties = packed.read(int.from_bytes(head[2:], "little"))
    return properties + _NO_SIZE if properties else b""


class _Unpacked(io.RawIOBase):
    """The content of the member *info* of *archive*, packed in a way
    :mod:`zipfile` does not bound: at most the size its index states."""

    def __init__(self, archive: BoundedZipFile, info: zipfile.ZipInfo) -> None:
        super().__init__()
        self._archive = archive
        self._info = info
        self._packed: IO[bytes] = io.BytesIO()  # to close, if none can be opened
        self._start()

    def _start(self) -> None:
        packed = copy.copy(self._info)
        packed.compress_type = zipfile.ZIP_STORED
        packed.file_size = packed.compress_size
        cast("Any", packed).CRC = None  # that of the content: checked here
        self._packed = self._archive.open_packed(packed)
        self._crc = 0
        self._done = 0
        self._input = b""
        kind = self._info.compress_type
        if kind == zipfile.ZIP_BZIP2:
            self._unpacker: Any = bz2.BZ2Decompressor()
        elif kind == zipfile.ZIP_LZMA:
            self._unpacker = lzma.LZMADecompressor(lzma.FORMAT_ALONE)
            self._input = _lzma_head(self._packed)
        else:
            zstd = importlib.import_module("compression.zstd")
            self._unpacker = zstd.ZstdDecompressor()

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._done

    def seek(self, offset: int, whence: int = io.SEEK_SET, /) -> int:
        """To a place in the content, read again from its start to get back."""
        base = {io.SEEK_CUR: self._done, io.SEEK_END: self._info.file_size}
        place = max(0, base.get(whence, 0) + offset)
        if place < self._done:
            self._packed.close()
            self._start()
        while self._done < place and self.read(min(_PIECE, place - self._done)):
            pass
        return self._done

    def readinto(self, buffer: Any, /) -> int:
        """Up to a piece of the content.

        Raises:
            zipfile.BadZipFile: The packed content is cut short, or the
                content is not of the checksum stated.
        """
        most = min(len(buffer), _PIECE, self._info.file_size - self._done)
        data = b""
        while most and not data and not self._unpacker.eof:
            if self._unpacker.needs_input and not self._input:
                self._input = self._packed.read(_PIECE)
                if not self._input:
                    _damaged("member cut short")
            try:
                data = self._unpacker.decompress(self._input, most)
            except lzma.LZMAError:
                _damaged("bad LZMA stream of a member")
            self._input = b""
        self._crc = zlib.crc32(data, self._crc)
        self._done += len(data)
        is_end = self._done == self._info.file_size or self._unpacker.eof
        if is_end and self._crc != self._info.CRC:
            _damaged("bad checksum of a member")
        buffer[: len(data)] = data
        return len(data)

    def close(self) -> None:
        self._packed.close()
        super().close()


class BoundedZipFile(zipfile.ZipFile):
    """A :class:`zipfile.ZipFile` to read, whose :meth:`open`, by which
    :meth:`~zipfile.ZipFile.read` goes too, holds a piece of a member at a
    time."""

    def open_packed(self, info: zipfile.ZipInfo) -> IO[bytes]:
        """The member *info* as :class:`zipfile.ZipFile` opens it."""
        return super().open(info)

    def open(
        self,
        name: str | zipfile.ZipInfo,
        mode: Literal["r", "w"] = "r",
        pwd: bytes | None = None,
        *,
        force_zip64: bool = False,
    ) -> IO[bytes]:
        """As :meth:`zipfile.ZipFile.open` does."""
        info = name if isinstance(name, zipfile.ZipInfo) else self.getinfo(name)
        if mode == "r" and pwd is None and info.compress_type in _UNBOUNDED:
            return io.BufferedReader(_Unpacked(self, info))
        return super().open(name, mode, pwd, force_zip64=force_zip64)
