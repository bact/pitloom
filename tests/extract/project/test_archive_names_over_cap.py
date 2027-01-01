# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An archive whose members, their size or their names are over a cap is
refused by each reader, with the one ``over-cap`` line.

See also: tests/core/test_archive_member_names.py (each cap's boundary).
"""

from __future__ import annotations

import gzip
import io
import tarfile
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.__main__ import main
from pitloom._embed_wheel import embed_sbom_in_wheel
from pitloom.core import _models_wheel_build_and_read, archive_member_names
from pitloom.extract.project._sdist_scan import scan_archive
from pitloom.extract.wheel import read_wheel
from pitloom.messages import CodedValueError
from pitloom.messages.wheels import WheelRefused

pytestmark = pytest.mark.platform

_WHEEL = "demo-1.0-py3-none-any.whl"
_METADATA = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"


def _archive(tmp_path: Path, name: str) -> Path:
    """An archive with a file under three nested directories."""
    path = tmp_path / name
    metadata = "demo-1.0.dist-info/METADATA" if name == _WHEEL else "demo-1.0/PKG-INFO"
    members = {metadata: _METADATA, "a/b/c/d.py": b""}
    if name.endswith(".tar.gz"):
        with tarfile.open(path, "w:gz") as tar:
            for member, data in members.items():
                info = tarfile.TarInfo(member)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        return path
    with zipfile.ZipFile(path, "w") as archive:
        for member, data in members.items():
            archive.writestr(zipfile.ZipInfo(member), data)
    return path


def _extracted(path: Path) -> object:
    # pylint: disable-next=protected-access
    return _models_wheel_build_and_read._extract_wheel_to_included_files(
        path, path.parent / "out"
    )


_READERS = pytest.mark.parametrize(
    ("name", "read"),
    [
        ("demo-1.0.zip", scan_archive),
        ("demo-1.0.tar.gz", scan_archive),
        (_WHEEL, read_wheel),
        (_WHEEL, _extracted),
    ],
    ids=["zip", "tar", "wheel", "build"],
)


@pytest.mark.parametrize(
    ("cap", "most", "shown"),
    [
        ("MAX_DIRECTORIES", 4, "3-directory archive-directories"),
        ("MAX_MEMBERS", 2, "1-member archive-members"),
        ("MAX_UNPACKED_BYTES", None, "%s-byte archive-unpacked-size"),
    ],
    ids=["directories", "members", "bytes"],
)
@_READERS
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_each_reader_refuses_an_archive_over_a_cap(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    read: Callable[[Path], object],
    cap: str,
    most: int | None,
    shown: str,
) -> None:
    path = _archive(tmp_path, name)
    if most is None:  # a tar's headers are unpacked too: two, and a padded one
        most = 3 * tarfile.BLOCKSIZE if name.endswith(".tar.gz") else len(_METADATA)
        shown = shown % (most - 1)
    monkeypatch.setattr(archive_member_names, cap, most)
    read(path)  # as many as the cap
    monkeypatch.setattr(archive_member_names, cap, most - 1)
    with pytest.raises(CodedValueError) as raised:
        read(path)
    assert raised.value.pitloom_code == "over-cap"
    assert str(raised.value) == (
        f"ARCHIVE='{name}': larger than the {shown} cap; archive refused"
    )


@pytest.mark.parametrize(
    ("command", "name"),
    [
        ("project", "demo-1.0.zip"),
        ("project", "demo-1.0.tar.gz"),
        ("wheel", _WHEEL),
        ("verify-wheel", _WHEEL),
    ],
)
def test_a_command_says_it_once_and_writes_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
    name: str,
) -> None:
    path = _archive(tmp_path, name)
    monkeypatch.setattr(archive_member_names, "MAX_DIRECTORY_CHARS", 9)
    out = tmp_path / "out.spdx3.json"
    to_file = [] if command == "verify-wheel" else ["-o", str(out)]
    monkeypatch.setattr("sys.argv", ["loom", command, str(path), *to_file])
    with pytest.raises(SystemExit) as stopped:
        raise SystemExit(main())
    assert stopped.value.code == 1
    assert not out.exists()
    err = capsys.readouterr().err
    assert err.count("ERROR: ") == 1
    assert (
        f"ARCHIVE='{name}': larger than the 9-character archive-directory-names cap; "
        "archive refused [over-cap]\n"
    ) in err


def test_an_embed_does_not_write_a_wheel_over_a_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The SBOM adds a directory of its own to the wheel's."""
    path = _archive(tmp_path, _WHEEL)
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr(zipfile.ZipInfo("demo-1.0.dist-info/RECORD"), b"")
    before = path.read_bytes()
    name = "a" * archive_member_names.MAX_NAME_CHARS + ".spdx3.json"
    with pytest.raises(WheelRefused, match="4096-character"):
        embed_sbom_in_wheel(path, "{}", sbom_filename=name)
    monkeypatch.setattr(archive_member_names, "MAX_DIRECTORIES", 4)
    with pytest.raises(WheelRefused, match="4-directory"):
        embed_sbom_in_wheel(path, "{}")
    assert path.read_bytes() == before
    assert [entry.name for entry in tmp_path.iterdir()] == [_WHEEL]
    monkeypatch.setattr(archive_member_names, "MAX_DIRECTORIES", 5)
    embed_sbom_in_wheel(path, "{}")
    read_wheel(path)
    embed_sbom_in_wheel(path, "{ }")  # again, over its own SBOM


@pytest.mark.parametrize("name", ["demo-1.0.zip", "demo-1.0.tar.gz"])
def test_every_kind_of_member_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """Directories and links are listed as files are."""
    path = tmp_path / name
    if name.endswith(".zip"):
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(zipfile.ZipInfo("a/"), b"")
            archive.writestr(zipfile.ZipInfo("b/"), b"")
    else:
        with tarfile.open(path, "w:gz") as tar:
            for member, kind in (("a", tarfile.DIRTYPE), ("b", tarfile.SYMTYPE)):
                info = tarfile.TarInfo(member)
                info.type, info.linkname = kind, "a"
                tar.addfile(info)
    monkeypatch.setattr(archive_member_names, "MAX_MEMBERS", 1)
    with pytest.raises(CodedValueError, match="1-member archive-members cap"):
        scan_archive(path)


def test_the_listing_of_a_tar_stops_at_the_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The archive breaks off after the member over the cap: a reader that
    lists it to its end first says that instead."""
    path = _archive(tmp_path, "demo-1.0.tar.gz")
    raw = gzip.decompress(path.read_bytes())
    path.write_bytes(gzip.compress(raw[: 2 * tarfile.BLOCKSIZE + 100], mtime=0))
    monkeypatch.setattr(archive_member_names, "MAX_UNPACKED_BYTES", 1)
    with pytest.raises(CodedValueError) as raised:
        scan_archive(path)
    assert raised.value.pitloom_code == "over-cap"


@pytest.mark.parametrize(
    ("cap", "most", "shown"),
    [("MAX_MEMBERS", 4, "3-member"), ("MAX_UNPACKED_BYTES", None, "-byte")],
)
def test_an_embed_does_not_write_a_wheel_over_a_size_cap(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    cap: str,
    most: int | None,
    shown: str,
) -> None:
    """Counted as the wheel is after the embed: with the SBOM and the new
    ``RECORD``, and without the SBOM it replaces."""
    path = _archive(tmp_path, _WHEEL)
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr(zipfile.ZipInfo("demo-1.0.dist-info/RECORD"), b"")
    before = path.read_bytes()
    if most is None:
        embed_sbom_in_wheel(path, "{}")
        with zipfile.ZipFile(path) as archive:
            most = sum(info.file_size for info in archive.infolist())
        path.write_bytes(before)
    monkeypatch.setattr(archive_member_names, cap, most - 1)
    with pytest.raises(WheelRefused, match=shown):
        embed_sbom_in_wheel(path, "{}")
    assert path.read_bytes() == before
    monkeypatch.setattr(archive_member_names, cap, most)
    embed_sbom_in_wheel(path, "{}")
    embed_sbom_in_wheel(path, "[]")  # again, over its own SBOM
    read_wheel(path)


def test_the_caps_are_past_the_largest_archives_of_pypi() -> None:
    """Numbers users are told of (docs/wheel-sbom.md)."""
    assert archive_member_names.MAX_MEMBERS == 200_000
    assert archive_member_names.MAX_UNPACKED_BYTES == 8 * 1024**3
