# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.archive_zip`: the index of a wheel or a
``.zip`` sdist is bounded before it is loaded.

See also: tests/extract/ai_model/test_zip_bounds.py (a model's ZIP),
tests/extract/project/test_archive_names_over_cap.py (the other caps).
"""

from __future__ import annotations

import io
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.__main__ import main
from pitloom.core import _models_wheel_build_and_read, archive_member_names, archive_zip
from pitloom.core.archive_zip import ArchiveZipFile
from pitloom.core.wheel_dist_info import open_wheel_zip
from pitloom.extract.project._sdist_scan import scan_archive
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.extract.wheel import read_wheel
from pitloom.messages import CodedValueError
from pitloom.messages.wheels import WheelRefused
from tests.extract.ai_model.zip_builders import (
    archive,
    directory,
    eocd,
    header,
    locator,
    zip64_fixed,
    zip64_record,
)

pytestmark = pytest.mark.platform

_WHEEL = "demo-1.0-py3-none-any.whl"
_SDIST = "demo-1.0.zip"
_MEMBERS = {
    _WHEEL: ("demo-1.0.dist-info/METADATA", "demo/a.py"),
    _SDIST: ("demo-1.0/PKG-INFO", "demo-1.0/a.py"),
}


def _demo(tmp_path: Path, name: str) -> tuple[Path, int]:
    """The wheel or sdist *name*, and the bytes of its index."""
    path = tmp_path / name
    with zipfile.ZipFile(path, "w") as made:
        for member in _MEMBERS[name]:
            text = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"
            made.writestr(zipfile.ZipInfo(member), text)
    return path, sum(46 + len(member) for member in _MEMBERS[name])


def _models(path: Path) -> object:
    return scan_wheel_for_ai_models(
        path, scan_usage=False, usage_hint=lambda: False, max_bytes=1000
    )


def _extracted(path: Path) -> object:
    # pylint: disable-next=protected-access
    return _models_wheel_build_and_read._extract_wheel_to_included_files(
        path, path.parent / "out"
    )


@pytest.mark.parametrize(
    ("name", "read"),
    [
        (_SDIST, scan_archive),
        (_WHEEL, read_wheel),
        (_WHEEL, _models),
        (_WHEEL, _extracted),
    ],
    ids=["sdist", "wheel", "models", "build"],
)
def test_each_reader_refuses_an_index_over_the_cap(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    read: Callable[[Path], object],
) -> None:
    path, size = _demo(tmp_path, name)
    monkeypatch.setattr(archive_member_names, "MAX_INDEX_BYTES", size)
    read(path)  # as long as the cap
    monkeypatch.setattr(archive_member_names, "MAX_INDEX_BYTES", size - 1)
    with pytest.raises(CodedValueError) as raised:
        read(path)
    assert raised.value.pitloom_code == "over-cap"
    assert isinstance(raised.value, WheelRefused) == (name == _WHEEL)
    assert str(raised.value) == (
        f"ARCHIVE='{name}': larger than the {size - 1}-byte archive-index cap; "
        "archive refused"
    )
    path.unlink()  # closed, or Windows refuses


@pytest.mark.parametrize(
    ("command", "name"),
    [("project", _SDIST), ("wheel", _WHEEL), ("embed-wheel", _WHEEL)],
)
def test_a_command_says_it_once_and_writes_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
    name: str,
) -> None:
    path, _ = _demo(tmp_path, name)
    before = path.read_bytes()
    monkeypatch.setattr(archive_member_names, "MAX_INDEX_BYTES", 50)
    to_file = [] if command == "embed-wheel" else ["-o", str(tmp_path / "out.json")]
    monkeypatch.setattr("sys.argv", ["loom", command, str(path), *to_file])
    assert main() == 1
    err = capsys.readouterr().err
    line = f"ARCHIVE='{name}': larger than the 50-byte archive-index cap"
    assert err.count("ERROR: ") == 1
    assert f"{line}; archive refused [over-cap]\n" in err
    assert [file.name for file in tmp_path.iterdir()] == [name]
    assert path.read_bytes() == before


#: The index of many members, longer than what is read to find it, in each form
#: of archive that zipfile reads.
_MANY = 2000
_INDEX = directory(_MANY)
_FORMS = {
    "plain": _INDEX + eocd(_MANY, len(_INDEX)),
    "count-understated": _INDEX + eocd(1, len(_INDEX)),
    "comment": _INDEX + eocd(_MANY, len(_INDEX), comment=b"c" * 65535),
    "junk-before": b"j" * 999 + _INDEX + eocd(_MANY, len(_INDEX)),
    "zip64": zip64_fixed(_MANY),
    "zip64-count-understated": (
        _INDEX
        + zip64_record(1, len(_INDEX), 0)
        + locator(len(_INDEX))
        + eocd(0xFFFF, 0xFFFFFFFF)
    ),
}


@pytest.mark.parametrize("data", _FORMS.values(), ids=_FORMS)
@pytest.mark.parametrize(
    ("cap", "most", "shown"),
    [
        ("MAX_INDEX_BYTES", len(_INDEX), "byte archive-index"),
        ("MAX_MEMBERS", _MANY, "member archive-members"),
    ],
    ids=["bytes", "members"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_cap_holds_for_what_is_loaded(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    data: bytes,
    cap: str,
    most: int,
    shown: str,
) -> None:
    """Whatever the end record says; and no entry is read from an index over
    the cap."""
    path = tmp_path / _SDIST
    path.write_bytes(data)
    monkeypatch.setattr(archive_member_names, cap, most)
    with ArchiveZipFile(path) as opened:
        assert len(opened.infolist()) == _MANY

    def read(*_args: object) -> None:
        raise AssertionError("an entry was read")

    monkeypatch.setattr(archive_member_names, cap, most - 1)
    monkeypatch.setattr(zipfile, "ZipInfo", read)
    with pytest.raises(CodedValueError, match=f"{most - 1}-{shown} cap"):
        ArchiveZipFile(path)


def test_more_members_than_a_plain_end_record_counts(tmp_path: Path) -> None:
    """ZIP64 begins at 65,535; a wheel of ``homeassistant`` has 59,915."""
    path = tmp_path / _SDIST
    path.write_bytes(zip64_fixed(65_536))
    with ArchiveZipFile(path) as opened:
        assert len(opened.infolist()) == 65_536


def test_an_index_size_understated_loads_no_more(tmp_path: Path) -> None:
    """zipfile takes what is before the index stated for junk."""
    path = tmp_path / _SDIST
    path.write_bytes(_INDEX + eocd(_MANY, len(header())))
    with ArchiveZipFile(path) as opened:
        assert len(opened.infolist()) == 1


def test_an_index_read_in_pieces_is_bounded_in_all(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # pylint: disable=protected-access
    monkeypatch.setattr(archive_member_names, "MAX_INDEX_BYTES", 1000)
    data = io.BytesIO(bytes(archive_zip._AROUND_INDEX + 2000))
    reader = archive_zip._IndexReader(data, _SDIST)
    for _ in range((archive_zip._AROUND_INDEX + 1000) // 500):
        reader.read(500)
    with pytest.raises(CodedValueError, match="1000-byte archive-index cap"):
        reader.read(500)


def test_a_read_to_the_end_is_bounded_by_what_is_left(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Python 3.10 reads so to find the end record."""
    monkeypatch.setattr(archive_member_names, "MAX_INDEX_BYTES", 10)
    data = io.BytesIO(bytes(90) + b"0123456789")
    # pylint: disable-next=protected-access
    reader = archive_zip._IndexReader(data, _SDIST)
    reader.seek(90)
    assert reader.read() == b"0123456789"
    reader.seek(89)
    with pytest.raises(CodedValueError, match="10-byte archive-index cap"):
        reader.read()


def test_the_members_are_read_without_that_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    content = b"PK\x01\x02" * 100_000
    path = tmp_path / _SDIST
    with zipfile.ZipFile(path, "w") as made:
        made.writestr("a", content)
    monkeypatch.setattr(archive_member_names, "MAX_INDEX_BYTES", 100)
    monkeypatch.setattr(archive_member_names, "MAX_MEMBERS", 1)
    with ArchiveZipFile(path) as opened:
        file = opened.fp
        assert opened.read("a") == content
    assert file is not None and file.closed


def test_a_file_that_is_no_archive_is_closed(tmp_path: Path) -> None:
    path = tmp_path / _SDIST
    path.write_bytes(b"no archive")
    with pytest.raises(zipfile.BadZipFile):
        ArchiveZipFile(path)
    path.unlink()
    with pytest.raises(FileNotFoundError):
        ArchiveZipFile(path)


def test_the_name_given_is_the_one_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A link's own name, not that of the file it leads to."""
    path = tmp_path / "stored"
    path.write_bytes(archive(2))
    monkeypatch.setattr(archive_member_names, "MAX_MEMBERS", 1)
    with pytest.raises(WheelRefused, match=f"ARCHIVE='{_WHEEL}': larger"):
        open_wheel_zip(path, name=_WHEEL)
