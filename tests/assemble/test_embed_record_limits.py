# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ``RECORD`` the embed does not read: one over its cap, judged by the size the
wheel's index states, and one that is not CSV. The wheel stays as it is.

See also: test_embed_refusal.py (a wheel without a ``RECORD``).
"""

from __future__ import annotations

import tracemalloc
import zipfile
import zlib
from collections.abc import Callable
from pathlib import Path
from unittest import mock

import pytest

from pitloom import _embed_wheel_record
from pitloom._wheel_sbom_location import read_wheel_member
from pitloom.core.archive_member_names import MAX_MEMBERS
from pitloom.core.wheel_dist_info import open_wheel_zip
from pitloom.embed import embed_sbom_in_wheel, embed_wheel_sbom
from pitloom.messages import code_of
from tests._wheel_fixtures import DIST_INFO, make_wheel, run_cli, spdx3_sbom

pytestmark = pytest.mark.platform

_NAME = "demo-1.0-py3-none-any.whl"
_RECORD = f"{DIST_INFO}/RECORD"
_ROWS = b"demo/__init__.py,,\n"
#: Longer than the longest field :mod:`csv` reads.
_LONG = _ROWS + b"x" * 131_073 + b",,\n"
_NOT_CSV = (
    f"ARCHIVE='{_NAME}' ENTRY='{_RECORD}': could not read (_csv.Error); wheel refused"
)


def _wheel(directory: Path, record: bytes, **extra: bytes) -> Path:
    members = {f"{DIST_INFO}/{name}": data for name, data in extra.items()}
    return make_wheel(directory, extra={_RECORD: record, **members})


def _state(path: Path) -> tuple[bytes, int, list[str]]:
    """The wheel's bytes and date, and what its folder holds."""
    names = sorted(p.name for p in path.parent.iterdir())
    return path.read_bytes(), path.stat().st_mtime_ns, names


def _over(limit: int) -> str:
    cap = f"larger than the {limit}-byte record-size cap"
    return f"ARCHIVE='{_NAME}': {cap}; archive refused"


def _record_size(wheel: Path) -> int:
    with zipfile.ZipFile(wheel) as zf:
        return zf.getinfo(_RECORD).file_size


def test_the_cap_holds_a_wheel_of_as_many_members_as_one_may_have() -> None:
    assert _embed_wheel_record.MAX_RECORD_BYTES == 64 * 1024 * 1024
    assert _embed_wheel_record.MAX_RECORD_BYTES // MAX_MEMBERS == 335


def test_a_record_over_the_cap_is_refused_before_it_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Also where the wheel is signed: ``--allow-signed-wheel`` would not help."""
    wheel = _wheel(tmp_path, _ROWS, **{"RECORD.jws": b"{}"})
    before = _state(wheel)
    monkeypatch.setattr(_embed_wheel_record, "MAX_RECORD_BYTES", len(_ROWS) - 1)
    with mock.patch.object(zipfile.ZipFile, "open", autospec=True) as opened:
        with pytest.raises(ValueError) as caught:
            embed_sbom_in_wheel(wheel, spdx3_sbom())
    assert str(caught.value) == _over(len(_ROWS) - 1)
    assert code_of(caught.value) == "over-cap"
    assert not opened.called and _state(wheel) == before


@pytest.mark.parametrize("room", [0, -1], ids=["at", "one-over"])
def test_the_record_written_has_the_same_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, room: int
) -> None:
    """The embed writes no ``RECORD`` it would refuse for its size."""
    first = _wheel(tmp_path / "first", _ROWS)
    embed_sbom_in_wheel(first, spdx3_sbom())
    limit = _record_size(first) + room
    wheel = _wheel(tmp_path / "second", _ROWS)
    before = _state(wheel)
    monkeypatch.setattr(_embed_wheel_record, "MAX_RECORD_BYTES", limit)
    assert len(_ROWS) < limit
    if room == 0:
        for _ in range(2):  # the second reads the RECORD at the cap
            embed_sbom_in_wheel(wheel, spdx3_sbom())
            assert _record_size(wheel) == limit
        return
    with pytest.raises(ValueError, match="record-size cap"):
        embed_sbom_in_wheel(wheel, spdx3_sbom())
    assert _state(wheel) == before


def _peak(read: Callable[[], object]) -> int:
    """The most bytes *read* holds at once."""
    tracemalloc.start()
    try:
        read()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def test_blank_lines_take_no_memory_of_their_own(tmp_path: Path) -> None:
    blank = b"\n" * 1_000_000
    with open_wheel_zip(_wheel(tmp_path, blank + _ROWS)) as zf:
        info = zf.getinfo(_RECORD)
        rows = _embed_wheel_record.read_record(zf, info, _NAME)
        assert rows == [["demo/__init__.py", "", ""]]
        peak = _peak(lambda: _embed_wheel_record.read_record(zf, info, _NAME))
    assert peak < 16 * len(blank)  # a row each would take over 56


def test_no_more_of_a_member_is_unpacked_than_the_index_states(tmp_path: Path) -> None:
    wheel = tmp_path / _NAME
    with zipfile.ZipFile(wheel, "w", zipfile.ZIP_DEFLATED) as made:
        made.writestr(_RECORD, bytes(20_000_000))
    with open_wheel_zip(wheel) as zf:
        info = zf.getinfo(_RECORD)
        info.file_size, info.CRC = 4, zlib.crc32(bytes(4))
        assert read_wheel_member(zf, info) == bytes(4)
        assert _peak(lambda: read_wheel_member(zf, info)) < 2_000_000


@pytest.mark.parametrize("record", [_LONG, b"a\rb,,\n"], ids=["field", "return"])
def test_a_record_that_is_not_csv_is_refused(tmp_path: Path, record: bytes) -> None:
    wheel = _wheel(tmp_path, record)
    before = _state(wheel)
    with pytest.raises(ValueError) as caught:
        embed_wheel_sbom(wheel)
    assert str(caught.value) == _NOT_CSV
    assert code_of(caught.value) == "wheel-unreadable" and _state(wheel) == before


@pytest.mark.parametrize(
    "argv",
    [["embed-wheel"], ["embed-wheel", "--sbom", "given.json"], ["wheel", "--embed"]],
    ids=["plain", "sbom", "wheel"],
)
@pytest.mark.parametrize("over", [True, False], ids=["over-cap", "not-csv"])
def test_each_command_refuses_and_leaves_the_wheel(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    over: bool,
) -> None:
    monkeypatch.chdir(tmp_path)
    Path("given.json").write_bytes(spdx3_sbom())
    wheel = _wheel(tmp_path / "w", _LONG)
    before = _state(wheel)
    said = f"{_NOT_CSV} [wheel-unreadable]"
    if over:
        monkeypatch.setattr(_embed_wheel_record, "MAX_RECORD_BYTES", 1000)
        said = f"{_over(1000)} [over-cap]"
    done = run_cli(monkeypatch, capsys, *argv, wheel)
    assert (done.status, done.out) == (1, [])
    assert [e for e in done.err if e.startswith("ERROR")] == [
        f"ERROR: loom {argv[0]}: {said}"
    ]
    assert _state(wheel) == before
