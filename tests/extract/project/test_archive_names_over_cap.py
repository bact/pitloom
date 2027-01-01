# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An archive whose member names are over a cap is refused by each reader,
with the one ``over-cap`` line.

See also: tests/core/test_archive_member_names.py (each cap's boundary).
"""

from __future__ import annotations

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


@_READERS
def test_each_reader_refuses_too_many_directories(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    read: Callable[[Path], object],
) -> None:
    path = _archive(tmp_path, name)
    monkeypatch.setattr(archive_member_names, "MAX_DIRECTORIES", 4)
    read(path)  # as many as the cap
    monkeypatch.setattr(archive_member_names, "MAX_DIRECTORIES", 3)
    with pytest.raises(CodedValueError) as raised:
        read(path)
    assert raised.value.pitloom_code == "over-cap"
    assert str(raised.value) == (
        f"ARCHIVE='{name}': larger than the 3-directory archive-directories cap; "
        "archive refused"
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
