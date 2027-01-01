# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.bounded_zip`: each member reads as
:mod:`zipfile` reads it, a piece at a time.

See also: tests/extract/project/test_archive_names_over_cap.py (the caps on
what an archive states).
"""

from __future__ import annotations

import bz2
import io
import tracemalloc
import zipfile
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import IO, Any, cast

import pytest

from pitloom.core.bounded_zip import BoundedZipFile
from pitloom.core.wheel_dist_info import open_wheel_zip

pytestmark = pytest.mark.platform

_CONTENT = bytes(range(256)) * 1000
_KINDS = {
    "stored": zipfile.ZIP_STORED,
    "deflated": zipfile.ZIP_DEFLATED,
    "bzip2": zipfile.ZIP_BZIP2,
    "lzma": zipfile.ZIP_LZMA,
    **({"zstd": 93} if hasattr(zipfile, "ZIP_ZSTANDARD") else {}),
}
_EACH = pytest.mark.parametrize("kind", _KINDS.values(), ids=_KINDS)
_LATER = pytest.mark.parametrize(
    "kind", list(_KINDS.values())[2:], ids=list(_KINDS)[2:]
)


def _archive(tmp_path: Path, kind: int, content: bytes = _CONTENT) -> Path:
    path = tmp_path / "x.zip"
    with zipfile.ZipFile(path, "w", kind) as archive:
        archive.writestr("a", content)
        archive.writestr("empty", b"")
    return path


class _Strict(zipfile.ZipFile):
    """:mod:`zipfile` as of Python 3.14.11, which refuses a member whose two
    headers state two compressions."""

    def open(self, name: Any, *args: Any, **kwargs: Any) -> IO[bytes]:
        info = name if isinstance(name, zipfile.ZipInfo) else self.getinfo(name)
        file = cast("IO[bytes]", self.fp)
        file.seek(info.header_offset + 8)
        if int.from_bytes(file.read(2), "little") != info.compress_type:
            raise zipfile.BadZipFile("Compression method differs")
        return super().open(name, *args, **kwargs)


class _StrictBounded(BoundedZipFile, _Strict):
    """:class:`BoundedZipFile` on that :mod:`zipfile`."""


def _changed(path: Path, change: Callable[[zipfile.ZipInfo], None]) -> BoundedZipFile:
    """*path*, open, with its index of ``a`` changed."""
    archive = BoundedZipFile(path)
    change(archive.getinfo("a"))
    return archive


@_EACH
def test_a_member_reads_as_zipfile_reads_it(tmp_path: Path, kind: int) -> None:
    with BoundedZipFile(_archive(tmp_path, kind)) as archive:
        assert archive.read("a") == _CONTENT
        assert archive.read(archive.getinfo("empty")) == b""
        assert archive.testzip() is None
        with archive.open("a") as member:
            assert member.read(7) == _CONTENT[:7]
            assert member.seekable()
            assert member.seek(200_000) == member.tell() == 200_000
            assert member.read(5) == _CONTENT[200_000:200_005]
            assert member.seek(-3, io.SEEK_END) == len(_CONTENT) - 3
            assert member.read() == _CONTENT[-3:]
            assert member.seek(300) == 300
            assert member.seek(20, io.SEEK_CUR) == 320
            assert member.read(9) == _CONTENT[320:329]


@_LATER
@pytest.mark.parametrize("stated", [100, 50_000_000], ids=["small", "whole"])
def test_a_member_is_unpacked_a_piece_at_a_time(
    tmp_path: Path, kind: int, stated: int
) -> None:
    path = _archive(tmp_path, kind, bytes(50_000_000))

    def change(info: zipfile.ZipInfo) -> None:
        info.file_size = stated

    size = 0
    with _changed(path, change) as archive:
        tracemalloc.start()
        try:
            with archive.open("a") as member:
                while size < stated - 100 and (piece := member.read(8192)):
                    size += len(piece)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
    assert size >= stated - 100
    assert peak < 20_000_000  # LZMA holds 8 MiB of what came before


@_LATER
def test_no_more_is_read_than_the_index_states(tmp_path: Path, kind: int) -> None:
    def change(info: zipfile.ZipInfo) -> None:
        info.file_size, info.CRC = 100, zlib.crc32(_CONTENT[:100])

    with _changed(_archive(tmp_path, kind), change) as archive:
        assert archive.read("a") == _CONTENT[:100]


@_LATER
@pytest.mark.parametrize("damage", ["checksum", "cut", "encrypted", "cut-at-once"])
def test_a_damaged_member_fails_as_in_zipfile(
    tmp_path: Path, kind: int, damage: str
) -> None:
    path = _archive(tmp_path, kind)

    def change(info: zipfile.ZipInfo) -> None:
        if damage == "checksum":
            info.CRC += 1
        elif damage == "encrypted":
            info.flag_bits |= 1
        else:
            info.compress_size = info.compress_size // 2 if damage == "cut" else 0

    with zipfile.ZipFile(path) as plain:
        change(plain.getinfo("a"))
        with pytest.raises((zipfile.BadZipFile, RuntimeError)) as expected:
            plain.read("a")
    with _changed(path, change) as archive:
        with pytest.raises(expected.type):
            archive.read("a")


@_EACH
def test_a_member_of_one_compression_reads_where_two_are_refused(
    tmp_path: Path, kind: int
) -> None:
    with _StrictBounded(_archive(tmp_path, kind)) as archive:
        assert archive.read("a") == _CONTENT


@_LATER
def test_a_member_of_two_compressions_fails_as_in_zipfile(
    tmp_path: Path, kind: int
) -> None:
    """The index states *kind*, the local header that it is stored."""
    path = _archive(tmp_path, kind)
    data = path.read_bytes()
    path.write_bytes(data[:8] + bytes(2) + data[10:])
    with _StrictBounded(path) as strict, pytest.raises(zipfile.BadZipFile):
        strict.read("a")

    def read(of: type[zipfile.ZipFile]) -> object:
        with of(path) as archive:
            try:
                return archive.read("a")
            except zipfile.BadZipFile as error:
                return str(error)

    assert read(BoundedZipFile) == read(zipfile.ZipFile)


@_LATER
def test_two_members_are_read_in_turn(tmp_path: Path, kind: int) -> None:
    """Also after bytes that are not of the archive, and once it is closed."""
    other = _CONTENT[::-1]
    path = _archive(tmp_path, kind)
    with zipfile.ZipFile(path, "a", zipfile.ZIP_DEFLATED) as plain:
        described = zipfile.ZipInfo("b")
        described.extra = b"\xfe\xca\x04\x00more"
        plain.writestr(described, other, kind)
        plain.writestr("c", other)
    path.write_bytes(b"#!/bin/sh\n" * 9 + path.read_bytes())
    with BoundedZipFile(path) as archive:
        members = [archive.open(name) for name in "abac"]
        file = cast("IO[bytes]", archive.fp)
    read = [b"", b"", b"", b""]
    while any(pieces := [member.read(5000) for member in members]):
        read = [whole + piece for whole, piece in zip(read, pieces, strict=True)]
    assert read == [_CONTENT, other, _CONTENT, other]
    members[0].seek(3)
    assert members[0].read(4) == _CONTENT[3:7]
    assert not file.closed
    for member in members:
        member.close()
    assert file.closed


@_LATER
def test_an_archive_that_ends_within_a_member_fails_as_in_zipfile(
    tmp_path: Path, kind: int
) -> None:
    path = _archive(tmp_path, kind)
    with zipfile.ZipFile(path) as plain:
        info = plain.getinfo("a")
    for of in (zipfile.ZipFile, BoundedZipFile):
        with of(io.BytesIO(path.read_bytes())) as archive:
            cast("Any", archive.fp).truncate(info.compress_size // 2)
            with pytest.raises(EOFError):
                archive.read(info)


def _encrypted(data: bytes, password: bytes) -> bytes:
    """*data* in the encryption :mod:`zipfile` reads and does not write."""
    keys = [0x12345678, 0x23456789, 0x34567890]

    def crc(byte: int, key: int) -> int:
        return zlib.crc32(bytes([byte]), key ^ 0xFFFFFFFF) ^ 0xFFFFFFFF

    def update(byte: int) -> None:
        keys[0] = crc(byte, keys[0])
        keys[1] = ((keys[1] + (keys[0] & 0xFF)) * 134775813 + 1) & 0xFFFFFFFF
        keys[2] = crc(keys[1] >> 24, keys[2])

    for byte in password:
        update(byte)
    done = bytearray()
    for byte in data:
        key = keys[2] | 2
        done.append(byte ^ (key * (key ^ 1) >> 8 & 0xFF))
        update(byte)
    return bytes(done)


@pytest.mark.parametrize("default", [True, False], ids=["of-archive", "given"])
def test_an_encrypted_member_is_read_with_its_password(
    tmp_path: Path, default: bool
) -> None:
    content, crc = b"content", zlib.crc32(b"content")
    head = bytes(11) + bytes([crc >> 24])  # its last byte tells the password
    packed = _encrypted(head + bz2.compress(content), b"word")
    path = _archive(tmp_path, zipfile.ZIP_STORED, packed)
    data = path.read_bytes()
    path.write_bytes(data[:8] + bytes([zipfile.ZIP_BZIP2, 0]) + data[10:])

    def encrypt(info: zipfile.ZipInfo) -> None:
        info.flag_bits |= 1
        info.compress_type = zipfile.ZIP_BZIP2
        info.file_size, info.CRC = len(content), crc

    with _changed(path, encrypt) as archive:
        with pytest.raises(RuntimeError, match="password"):
            archive.read("a")
        archive.setpassword(b"word" if default else b"other")
        assert archive.read("a", None if default else b"word") == content


def test_an_archive_is_written_as_zipfile_writes_it(tmp_path: Path) -> None:
    path = tmp_path / "x.zip"
    with BoundedZipFile(path, "w", zipfile.ZIP_BZIP2) as archive:
        archive.writestr("a", b"b")
    with zipfile.ZipFile(path) as plain:
        assert plain.read("a") == b"b"


def test_what_opens_a_wheel_reads_it_so(tmp_path: Path) -> None:
    path = _archive(tmp_path, zipfile.ZIP_BZIP2).rename(tmp_path / "x.whl")
    with open_wheel_zip(path) as archive:
        assert isinstance(archive, BoundedZipFile)


def test_a_damaged_lzma_stream_is_a_bad_archive(tmp_path: Path) -> None:
    path = _archive(tmp_path, zipfile.ZIP_LZMA)
    with zipfile.ZipFile(path) as plain:
        size = plain.getinfo("a").compress_size
    start = 30 + len("a") + 9  # the local header, the name, the LZMA properties
    whole = path.read_bytes()
    path.write_bytes(whole[:start] + b"\xff" * (size - 9) + whole[start + size - 9 :])
    with BoundedZipFile(path) as archive, pytest.raises(zipfile.BadZipFile):
        archive.read("a")
