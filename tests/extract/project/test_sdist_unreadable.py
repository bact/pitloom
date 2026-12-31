# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A damaged sdist given as a project: one ``sdist-unreadable`` line that
names the archive, and the member that could not be read, on every surface.

See also: tests/test_unreadable_input_surfaces.py (one the system refuses).
"""

from __future__ import annotations

import errno
import gzip
import io
import os
import tarfile
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.internal_error import InternalError
from pitloom.extract._license_link import ArchiveLinks
from pitloom.extract.project import _sdist_scan
from pitloom.extract.project._sdist_scan import read_named_member
from pitloom.messages import CodedValueError, code_of
from tests._wheel_fixtures import run_cli

pytestmark = pytest.mark.platform  # archives

_PKG_INFO = "x-1/PKG-INFO"
_LICENSE = "x-1/LICENSE"
_HEADERS = b"Metadata-Version: 2.1\nName: x\nVersion: 1\n"
#: The offsets of a central directory record's fields.
_FLAGS, _METHOD = 8, 10
#: The offset of the compression method in a member's own header.
_LOCAL_METHOD = 8


def _zip(method: int = zipfile.ZIP_STORED) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", method) as archive:
        for name in (_PKG_INFO, "x-1/a.py"):
            info = zipfile.ZipInfo(name)
            info.compress_type = method
            archive.writestr(info, _HEADERS)
    return buffer.getvalue()


def _tar(pax: dict[str, str] | None = None) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        info = tarfile.TarInfo(_PKG_INFO)
        info.size, info.pax_headers = len(_HEADERS), pax or {}
        archive.addfile(info, io.BytesIO(_HEADERS))
    return buffer.getvalue()


def _patched(data: bytes, field: int, value: int) -> bytes:
    """*data*, a ZIP, with *value* in *field* of its first directory record."""
    at = data.index(b"PK\x01\x02") + field
    return data[:at] + bytes([value]) + data[at + 1 :]


def _method_patched(data: bytes, value: int) -> bytes:
    """*data*, a ZIP, with the compression method *value* in its first
    directory record and in that member's own header: some Python releases
    compare the two first."""
    at = data.index(b"PK\x03\x04") + _LOCAL_METHOD
    data = data[:at] + bytes([value]) + data[at + 1 :]
    return _patched(data, _METHOD, value)


def _bad_stream(method: int) -> bytes:
    """A ZIP of *method* whose first member's compressed bytes are damaged."""
    data = bytearray(_zip(method))
    start = data.index(_PKG_INFO.encode()) + len(_PKG_INFO)
    data[start : start + 24] = b"\xff" * 24
    return bytes(data)


def _linked(method: int) -> bytes:
    """A ZIP whose ``LICENSE`` is a link, its data, of *method*, damaged."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(zipfile.ZipInfo(_PKG_INFO), _HEADERS)
        link = zipfile.ZipInfo(_LICENSE)
        link.create_system, link.external_attr = 3, 0o120777 << 16
        link.compress_type = method
        archive.writestr(link, "COPYING-IN-FULL")
    data = bytearray(buffer.getvalue())
    start = data.index(_LICENSE.encode()) + len(_LICENSE)
    data[start : start + 12] = b"\xff" * 12
    return bytes(data)


_WHOLE = "could not open as a ZIP or tar archive"
_MEMBER = f"ENTRY='{_PKG_INFO}': could not read"
_LINK = f"ENTRY='{_LICENSE}': could not read"
_CASES: dict[str, tuple[str, Callable[[], bytes], str, str]] = {
    "zip-text": ("x.zip", lambda: b"no archive", _WHOLE, "zipfile.BadZipFile"),
    "zip-empty": ("x.zip", lambda: b"", _WHOLE, "zipfile.BadZipFile"),
    "zip-upper": ("X.ZIP", lambda: b"no archive", _WHOLE, "zipfile.BadZipFile"),
    "zip-is-tar": ("x.zip", _tar, _WHOLE, "zipfile.BadZipFile"),
    "zip-crc": (
        "x.zip",
        lambda: _zip().replace(b"Name: x", b"Name: y", 1),
        _MEMBER,
        "zipfile.BadZipFile",
    ),
    "zip-encrypted": (
        "x.zip",
        lambda: _patched(_zip(), _FLAGS, 1),
        _MEMBER,
        "RuntimeError",
    ),
    "zip-method": (
        "x.zip",
        lambda: _method_patched(_zip(), 99),
        _MEMBER,
        "NotImplementedError",
    ),
    # an OSError with no errno
    "zip-bz2": (
        "x.zip",
        lambda: _bad_stream(zipfile.ZIP_BZIP2),
        _MEMBER,
        "OSError",
    ),
    "zip-link": (
        "x.zip",
        lambda: _linked(zipfile.ZIP_STORED),
        _LINK,
        "zipfile.BadZipFile",
    ),
    "zip-link-bz2": (
        "x.zip",
        lambda: _linked(zipfile.ZIP_BZIP2),
        _LINK,
        "OSError",
    ),
    # its directory then states offsets before the start: a seek is EINVAL
    "zip-no-start": ("x.zip", lambda: _zip()[60:], _MEMBER, "OSError"),
    "tar-xz-text": ("x.tar.xz", lambda: b"no archive", _WHOLE, "tarfile.ReadError"),
    "tar-text": ("x.tar.gz", lambda: b"no archive", _WHOLE, "tarfile.ReadError"),
    "tar-is-zip": ("x.tgz", _zip, _WHOLE, "tarfile.ReadError"),
    "tar-cut": ("x.tar.gz", lambda: _tar()[:40], _WHOLE, "EOFError"),
    "tar-sparse-number": (
        "x.tar.gz",
        lambda: _tar(pax={"GNU.sparse.map": "a,b", "GNU.sparse.size": "z"}),
        _WHOLE,
        "ValueError",
    ),
}


@pytest.mark.parametrize("case", _CASES)
def test_a_damaged_sdist_is_named_on_every_surface(
    case: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    name, build, what, why = _CASES[case]
    sdist = tmp_path / name
    sdist.write_bytes(build())
    out = tmp_path / "o.json"

    said = [
        run_cli(monkeypatch, capsys, command, sdist, "-o", out)
        for command in ("project", "generate")
    ]
    with pytest.raises(CodedValueError) as caught:
        generate_project_sbom(sdist)

    assert code_of(caught.value) == "sdist-unreadable"
    text = str(caught.value)
    assert text.startswith(f"ARCHIVE='{name}'")
    assert f"{what} ({why}" in text and text.endswith("; sdist refused")
    for run in said:
        assert run.status == 1 and run.codes == ["sdist-unreadable"]
        assert run.err[-1].endswith(f": {text} [sdist-unreadable]")
    assert not out.exists()


def test_a_fault_of_pitloom_is_not_the_sdists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sdist = tmp_path / "x.zip"
    sdist.write_bytes(_zip())

    def fault(*_args: object, **_kwargs: object) -> None:
        raise InternalError("a fault")

    monkeypatch.setattr(_sdist_scan, "file_members", fault)
    with pytest.raises(InternalError, match="a fault"):
        generate_project_sbom(sdist)


def test_a_licence_file_read_alone_names_the_member(tmp_path: Path) -> None:
    sdist = tmp_path / "x.zip"
    sdist.write_bytes(_zip().replace(b"Name: x", b"Name: y", 1))
    with pytest.raises(CodedValueError) as caught:
        read_named_member(sdist, "PKG-INFO")
    assert _MEMBER in str(caught.value)


@pytest.mark.parametrize("error", [OverflowError, MemoryError, RecursionError])
def test_a_header_past_what_python_holds_is_damage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: type[Exception]
) -> None:
    """What a tar header's size raises depends on the Python version."""

    def members(_: tarfile.TarFile) -> list[tarfile.TarInfo]:
        raise error

    path = tmp_path / "x-1.tar.gz"
    path.write_bytes(_tar())
    monkeypatch.setattr(tarfile.TarFile, "getmembers", members)
    with pytest.raises(CodedValueError, match=error.__name__) as raised:
        _sdist_scan.scan_archive(path)
    assert code_of(raised.value) == "sdist-unreadable"


@pytest.mark.parametrize("kind", [b"L", b"x"], ids=["name", "extended"])
@pytest.mark.parametrize("power", [62, 64])
def test_a_tar_header_of_a_huge_size_has_no_bare_error(
    tmp_path: Path, kind: bytes, power: int
) -> None:
    info = tarfile.TarInfo("h")
    info.size, info.type = 2**power, kind
    path = tmp_path / "x-1.tar.gz"
    path.write_bytes(gzip.compress(info.tobuf(tarfile.GNU_FORMAT) + b"\0" * 1024))
    with pytest.raises(ValueError, match="x-1.tar.gz") as raised:
        generate_project_sbom(path, output_path=tmp_path / "o.json")
    assert code_of(raised.value) is not None


@pytest.mark.parametrize("number", [errno.EIO, errno.EACCES])
def test_a_licence_link_the_system_does_not_read_refuses_the_sdist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, number: int
) -> None:
    """As a file of the sdist is, not a link to no member."""

    def follow(_self: ArchiveLinks, _name: str, _files: object) -> str | None:
        raise OSError(number, os.strerror(number))

    path = tmp_path / "x-1.zip"
    path.write_bytes(_linked(zipfile.ZIP_STORED))
    monkeypatch.setattr(ArchiveLinks, "follow", follow)
    with pytest.raises(OSError, match="x-1.zip") as raised:
        _sdist_scan.scan_archive(path)
    assert code_of(raised.value) == "file-unreadable"
