# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A tar sdist whose headers state more than the archive holds.

See also: tests/extract/project/test_sdist_unreadable.py (a damaged one).
"""

from __future__ import annotations

import gzip
import hashlib
import io
import shutil
import tarfile
from pathlib import Path

import pytest

from pitloom.core import archive_member_names
from pitloom.core.archive_member_names import MAX_NAME_CHARS
from pitloom.extract.project import _sdist_tar
from pitloom.extract.project._sdist_scan import scan_archive
from pitloom.extract.project._sdist_tar import (
    MAX_HOLE_BYTES,
    MAX_PARTS,
    MAX_SHARED_CHARS,
    MAX_SHARED_ENTRIES,
    MAX_STEP_BYTES,
    MAX_STEP_READS,
    CheckedTarFile,
)
from pitloom.messages import CodedValueError
from tests._git_http_server import git

pytestmark = pytest.mark.platform

_BLOCK = tarfile.BLOCKSIZE


def _header(name: str, size: int, kind: bytes = tarfile.REGTYPE) -> bytes:
    info = tarfile.TarInfo(name)
    info.size, info.type = size, kind
    return info.tobuf(tarfile.GNU_FORMAT)


def _padded(data: bytes) -> bytes:
    return data + b"\0" * (-len(data) % _BLOCK)


def _file(name: str, data: bytes = b"x") -> bytes:
    return _header(f"x-1/{name}", len(data)) + _padded(data)


def _extended(*records: tuple[str, str], kind: bytes = tarfile.XHDTYPE) -> bytes:
    """A header of *records*, for the next member, or with *kind*
    ``tarfile.XGLTYPE`` for every later one."""
    data = b""
    for key, value in records:
        text = f" {key}={value}\n".encode()
        size = len(text)
        while len(str(size)) + len(text) != size:
            size = len(str(size)) + len(text)
        data += str(size).encode() + text
    return _header("ext", len(data), kind) + _padded(data)


def _shared(*records: tuple[str, str]) -> bytes:
    return _extended(*records, kind=tarfile.XGLTYPE)


def _sparse(parts: str, size: int, data: bytes = b"y") -> bytes:
    return _extended(("GNU.sparse.map", parts), ("GNU.sparse.size", str(size))) + _file(
        "sparse", data
    )


def _old_sparse(size: int, data: bytes, *parts: tuple[int, int]) -> bytes:
    """A member as ``tar -S`` writes it: four places for *parts*, those not
    used empty, and 21 in each block after it."""
    head = bytearray(_header("x-1/s", len(data), tarfile.GNUTYPE_SPARSE))
    places = [b"%011o\0%011o\0" % part for part in parts]
    first = b"".join(places[:4])
    head[386 : 386 + len(first)] = first
    head[482] = len(places) > 4
    head[483:495] = b"%011o\0" % size
    more = b""
    for start in range(4, len(places), 21):
        block = b"".join(places[start : start + 21]).ljust(504, b"\0")
        more += block + bytes([start + 21 < len(places)]) + b"\0" * 7
    head[148:156] = b" " * 8
    head[148:156] = b"%06o\0 " % sum(head)
    return bytes(head) + more + _padded(data)


#: The next member's content begins with its map.
_MAP_IN_CONTENT = _extended(("GNU.sparse.major", "1"), ("GNU.sparse.minor", "0"))
#: The forms ``tar -S`` writes a map in.
_FORMS = ("old", "0.0", "0.1", "1.0")
_PARTS_CAP = "1300-part archive-member-parts"


def _in_parts(count: int, form: str) -> list[bytes]:
    """A member of *count* one-byte parts, a hole after each."""
    parts, data, size = [(2 * i, 1) for i in range(count)], b"y" * count, 2 * count
    if form == "old":
        return [_old_sparse(size, data, *parts)]
    if form == "0.1":
        return [_sparse(",".join(f"{a},{b}" for a, b in parts), size, data)]
    if form == "0.0":
        records = [("GNU.sparse.size", str(size)), ("GNU.sparse.numblocks", str(count))]
        for start, length in parts:
            records.append(("GNU.sparse.offset", str(start)))
            records.append(("GNU.sparse.numbytes", str(length)))
        return [_extended(*records), _file("s", data)]
    lines = "\n".join(str(n) for part in ((count,), *parts) for n in part) + "\n"
    head = [("GNU.sparse.major", "1"), ("GNU.sparse.minor", "0")]
    head += [("GNU.sparse.realsize", str(size)), ("GNU.sparse.name", "x-1/s")]
    return [_extended(*head), _file("m", _padded(lines.encode()) + data)]


_PKG_INFO = _file("PKG-INFO", b"Metadata-Version: 2.1\nName: x\nVersion: 1\n")


def _sdist(tmp_path: Path, *members: bytes) -> Path:
    path = tmp_path / "x-1.tar.gz"
    data = _PKG_INFO + b"".join(members) + b"\0" * 2 * _BLOCK
    path.write_bytes(gzip.compress(data, mtime=0))
    return path


def _cut_continuation() -> bytes:
    """An old sparse header that says another block follows; none does."""
    head = bytearray(_header("x-1/s", 0, tarfile.GNUTYPE_SPARSE))
    head[482] = 1
    head[148:156] = b" " * 8
    head[148:156] = b"%06o\0 " % sum(head)
    return bytes(head)


@pytest.mark.parametrize(
    "members",
    [
        [_sparse("5,1,0,1", 6, b"yy")],
        [_sparse("0,3,2,1", 6, b"yyyy")],
        [_sparse("0,-1", 6)],
        [_sparse("0,9", 6, b"y" * 9)],
        [_sparse("0,600", 600)],
        [_extended(("GNU.sparse.realsize", "600")), _file("a"), _file("b")],
        [_extended(("GNU.sparse.realsize", "-1")), _file("a")],
        [_shared(("path", "p")), _file("a")],
        [_shared(("linkpath", "p")), _file("a")],
        [_shared(("size", "1")), _file("a")],
        [_shared(("GNU.sparse.map", "0,1")), _file("a")],
        [_MAP_IN_CONTENT, _header("x-1/d", 0, tarfile.DIRTYPE), _header("0\n", 0)],
        [_file("a", b"a" * _BLOCK), _cut_continuation()],
    ],
    ids=[
        "backwards",
        "overlap",
        "negative-part",
        "part-past-size",
        "part-past-room",
        "size-past-room",
        "negative-size",
        "shared-path",
        "shared-link",
        "shared-size",
        "shared-sparse",
        "directory-with-a-map",
        "cut",
    ],
)
def test_headers_that_cannot_be_are_refused(
    tmp_path: Path, members: list[bytes]
) -> None:
    path = _sdist(tmp_path, *members)
    if members[-1] == _cut_continuation():
        path.write_bytes(gzip.compress(_PKG_INFO + b"".join(members), mtime=0))
    with pytest.raises(ValueError, match="tarfile.ReadError") as raised:
        scan_archive(path)
    assert getattr(raised.value, "pitloom_code", None) == "sdist-unreadable"


@pytest.mark.parametrize(
    ("members", "cap"),
    [
        ([_sparse("0,1", 10**12)], "268435456-byte archive-member-holes"),
        (
            [_sparse("0,1", MAX_HOLE_BYTES // 2 + 2)] * 2,
            "268435456-byte archive-member-holes",
        ),
        (
            [_shared(*[(f"k{i}", "") for i in range(65)]), _file("a")],
            "64-entry archive-shared-headers",
        ),
        (
            [_shared(("comment", "p" * MAX_SHARED_CHARS)), _file("a")],
            "8192-character archive-shared-headers",
        ),
        (
            [_shared(("comment", "p" * MAX_STEP_BYTES)), _file("a")],
            "131072-byte archive-member-headers",
        ),
        (
            [*[_extended(("comment", "c"))] * MAX_STEP_READS, _file("a")],
            "128-block archive-member-headers",
        ),
        (
            [*[_extended(("comment", "c" * (MAX_STEP_BYTES // 4)))] * 4, _file("a")],
            "131072-byte archive-member-headers",
        ),
        *((_in_parts(MAX_PARTS + 1, form), _PARTS_CAP) for form in _FORMS),
        (_in_parts(5000, "old"), "128-block archive-member-headers"),
    ],
    ids=[
        "holes",
        "holes-of-two",
        "shared-entries",
        "shared-chars",
        "one-large-header",
        "many-headers",
        "large-headers",
        *(f"parts-{form}" for form in _FORMS),
        "many-parts",
    ],
)
def test_headers_past_a_bound_are_refused(
    tmp_path: Path, members: list[bytes], cap: str
) -> None:
    with pytest.raises(ValueError, match="cap; archive refused") as raised:
        scan_archive(_sdist(tmp_path, *members))
    assert str(raised.value) == (
        f"ARCHIVE='x-1.tar.gz': larger than the {cap} cap; archive refused"
    )
    assert getattr(raised.value, "pitloom_code", None) == "over-cap"


def test_a_git_archive_is_read(tmp_path: Path) -> None:
    """Its one header for every member is a comment, the commit."""
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "PKG-INFO").write_bytes(b"Metadata-Version: 2.1\nName: x\nVersion: 1\n")
    (repo / ("n" * 100)).write_bytes(b"long name")
    git(repo, "init", "-q")
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "m")
    path = tmp_path / "x-1.tar.gz"
    git(repo, "archive", "--prefix=x-1/", "--output", str(path), "HEAD")
    with tarfile.open(path) as archive:
        assert archive.getnames() and set(archive.pax_headers) == {"comment"}
    assert sorted(file.distribution_path for file in scan_archive(path).files) == [
        "x-1/PKG-INFO",
        "x-1/" + "n" * 100,
    ]


@pytest.mark.parametrize("key", ["path", "linkpath"])
def test_a_name_over_its_cap_is_refused(tmp_path: Path, key: str) -> None:
    long = _extended((key, "p" * (MAX_NAME_CHARS + 1)))
    with pytest.raises(ValueError, match="archive-member-name cap") as raised:
        scan_archive(_sdist(tmp_path, long, _file("a")))
    assert getattr(raised.value, "pitloom_code", None) == "over-cap"
    assert str(raised.value).startswith("ARCHIVE='x-1.tar.gz': ")


@pytest.mark.parametrize(
    ("members", "sizes"),
    [
        ([_sparse("1,1,4,2", 9, b"abc")], [9]),
        ([_sparse("0,0,3,0", 3, b"")], [3]),
        ([_shared(("sizes", "1"), ("pathology", "p")), _file("a")], [1]),
        (
            [
                _shared(("mtime", "1.5"), ("uname", "u"), ("gid", "7"), ("gname", "g")),
                _file("a"),
            ],
            [1],
        ),
        *((_in_parts(MAX_PARTS, form), [2 * MAX_PARTS]) for form in _FORMS),
        ([_old_sparse(9000, b"d" * 512, (4096, 512), (9000, 0))], [9000]),
        ([_old_sparse(5000, b"", (5000, 0))], [5000]),
        ([_MAP_IN_CONTENT, _file("m", _padded(b"1\n2\n3\n") + b"abc")], [515]),
        ([_extended(("path", "p" * MAX_NAME_CHARS)), _file("a")], [1]),
        (
            [_shared(*[(f"k{i}", "") for i in range(MAX_SHARED_ENTRIES)]), _file("a")],
            [1],
        ),
        ([_shared(("k", "p" * (MAX_SHARED_CHARS - 1))), _file("a")], [1]),
        ([*[_extended(("comment", "c"))] * (MAX_STEP_READS // 2 - 1), _file("a")], [1]),
        ([_header("x-1/d/", 0, tarfile.DIRTYPE), _file("a", b"")], [0]),
        ([_file("big", b"b" * (MAX_STEP_BYTES * 2))], [MAX_STEP_BYTES * 2]),
    ],
    ids=[
        "sparse",
        "all-holes",
        "shared-of-a-like-name",
        "shared-dates-and-owner",
        *(f"parts-{form}" for form in _FORMS),
        "old",
        "old-all-holes",
        "map",
        "name",
        "entries",
        "chars",
        "headers",
        "directory",
        "large",
    ],
)
def test_headers_up_to_a_bound_are_read_as_tarfile_does(
    tmp_path: Path, members: list[bytes], sizes: list[int]
) -> None:
    path = _sdist(tmp_path, *members)
    files = {file.distribution_path: file for file in scan_archive(path).files}
    with tarfile.open(path) as archive:
        plain = {
            member.name: hashlib.sha256(stream.read()).hexdigest()
            for member in archive.getmembers()
            if (stream := archive.extractfile(member)) is not None
        }
        assert [m.size for m in archive.getmembers() if m.isfile()][1:] == sizes
    assert {name: file.digest_sha256 for name, file in files.items()} == plain


def test_holes_up_to_the_bound_are_allowed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_sdist_tar, "MAX_HOLE_BYTES", 10)
    assert len(scan_archive(_sdist(tmp_path, _sparse("0,1", 11))).files) == 2
    with pytest.raises(ValueError, match="10-byte archive-member-holes cap"):
        scan_archive(_sdist(tmp_path, _sparse("0,1", 12)))


def test_a_listing_that_does_not_move_on_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Older Pythons step back on a negative size."""
    data = io.BytesIO(_PKG_INFO + _file("a") + b"\0" * 2 * _BLOCK)
    with CheckedTarFile.open(fileobj=data) as archive:
        plain = tarfile.TarFile.next

        def back(self: tarfile.TarFile) -> tarfile.TarInfo | None:
            begin = self.offset
            member = plain(self)
            self.offset = begin
            return member

        assert archive.next() is not None  # the one read on opening
        monkeypatch.setattr(tarfile.TarFile, "next", back)
        with pytest.raises(tarfile.ReadError, match="ends before"):
            archive.next()


@pytest.mark.parametrize(
    ("tail", "said"),
    [
        (b"\0" * 2 * _BLOCK, 0),
        (b"\0" * _BLOCK, 0),
        (b"", 1),
        (_file("b")[:100], 1),
        (_file("b")[:148] + b"9" + _file("b")[149:], 1),
    ],
    ids=["two-blocks", "one-block", "cut", "cut-header", "bad-checksum"],
)
def test_a_list_that_breaks_off_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, tail: bytes, said: int
) -> None:
    path = tmp_path / "x-1.tar.gz"
    path.write_bytes(gzip.compress(_PKG_INFO + _file("a") + tail, mtime=0))
    scan_archive(path, root_only=True)  # for --verbose, beside a full one
    assert not caplog.records
    names = [file.physical_path for file in scan_archive(path).files]
    assert names == ["PKG-INFO", "a"]
    assert [record.getMessage() for record in caplog.records] == [
        "ARCHIVE='x-1.tar.gz': no end-of-archive mark after the last member "
        "read; members after it, if any, not listed"
    ] * said


def test_holes_count_as_unpacked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """They take no room in the tar, and are hashed as zeros."""
    path = _sdist(tmp_path, _sparse("1000000,1", 1_000_001))
    monkeypatch.setattr(archive_member_names, "MAX_UNPACKED_BYTES", 1_000_000)
    with pytest.raises(CodedValueError, match="1000000-byte archive-unpacked-size"):
        scan_archive(path)


def test_the_size_of_a_member_counts_before_it_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _sdist(tmp_path, _file("a", b"a" * 5000))
    monkeypatch.setattr(archive_member_names, "MAX_UNPACKED_BYTES", 5000)
    with pytest.raises(CodedValueError, match="5000-byte archive-unpacked-size"):
        scan_archive(path)
