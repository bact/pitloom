# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.archive_read_time`: the processor time of the
reads of one wheel or sdist is limited. The time here is made up: every read of
an archive takes a set number of seconds.

See also: tests/core/test_archive_zip.py, tests/extract/project/test_sdist_tar.py
(the caps on the size of an archive).
"""

from __future__ import annotations

import gzip
import io
import itertools
import tarfile
import threading
import zipfile
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from pitloom.__main__ import main
from pitloom.core import _models_wheel_build_and_read, archive_read_time
from pitloom.core.archive_read_time import ARCHIVE_READ_SECONDS, ReadTime
from pitloom.core.archive_zip import ArchiveZipFile
from pitloom.core.temp_dirs import registered_temp_dir
from pitloom.extract import _model_file_read
from pitloom.extract.project._sdist_tar import CheckedTarFile
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.messages import CodedValueError
from pitloom.messages.wheels import WheelRefused
from tests._wheel_models import safetensors_bytes

pytestmark = pytest.mark.platform

_WHEEL = "demo-1.0-py3-none-any.whl"
_META = b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"
_LINE = "ARCHIVE={!r}: reading took over 120 seconds of processor time; archive refused"
_MIB = 1024 * 1024


class _Clock:
    """Each read takes :attr:`step` seconds."""

    def __init__(self) -> None:
        self.now = 0.0
        self.step = 0.0
        self.calls = 0

    def __call__(self) -> float:
        self.calls += 1
        if self.calls % 2 == 0:  # the look after a read
            self.now += self.step
        return self.now

    @property
    def reads(self) -> int:
        """How many reads were measured."""
        return self.calls // 2


@pytest.fixture(name="clock")
def _clock(monkeypatch: pytest.MonkeyPatch) -> _Clock:
    clock = _Clock()
    monkeypatch.setattr(archive_read_time, "thread_time", clock)
    return clock


def _wheel(path: Path, **extra: bytes) -> Path:
    with zipfile.ZipFile(path, "w") as made:
        for name, data in {
            "demo-1.0.dist-info/METADATA": _META,
            "demo-1.0.dist-info/WHEEL": b"Wheel-Version: 1.0\nTag: py3-none-any\n",
            "demo-1.0.dist-info/RECORD": b"",
            "demo/a.py": b"import onnx\n",
            "demo/b.py": b"import onnx\n",
            **extra,
        }.items():
            made.writestr(zipfile.ZipInfo(name), data)
    return path


def _tar(path: Path, mode: str = "w:gz", size: int = 10) -> Path:
    with tarfile.open(path, mode) as made:  # type: ignore[call-overload]
        for name, data in (("PKG-INFO", _META), ("a.bin", b"a" * size), ("b", b"b")):
            member = tarfile.TarInfo(f"demo-1.0/{name}")
            member.size = len(data)
            made.addfile(member, io.BytesIO(data))
    return path


def _zip_sdist(path: Path) -> Path:
    with zipfile.ZipFile(path, "w") as made:
        made.writestr(zipfile.ZipInfo("demo-1.0/PKG-INFO"), _META)
    return path


def test_the_limit_is_over_120_seconds_not_at_them(clock: _Clock) -> None:
    clock.step = ARCHIVE_READ_SECONDS / 2
    time = ReadTime("a.tar.gz")
    assert time.counted(bytes, 1) == b"\0"
    assert time.counted(bytes, 2) == b"\0\0"  # 120 seconds in all
    clock.step = 0.001
    with pytest.raises(CodedValueError) as refused:
        time.counted(bytes, 1)
    assert str(refused.value) == _LINE.format("a.tar.gz")
    reads = clock.reads
    with pytest.raises(CodedValueError):
        time.counted(bytes, 1)
    assert clock.reads == reads  # not read once refused


def test_a_read_that_fails_is_counted(clock: _Clock) -> None:
    def fail(_size: int) -> bytes:
        raise OSError("no")

    time = ReadTime(_WHEEL)
    with pytest.raises(OSError):
        time.counted(fail, 1)
    clock.step = ARCHIVE_READ_SECONDS + 1
    with pytest.raises(WheelRefused):
        time.counted(fail, 1)


def test_an_interrupt_in_the_read_over_the_limit_stays_one(clock: _Clock) -> None:
    def interrupted(_size: int) -> bytes:
        raise KeyboardInterrupt

    clock.step = ARCHIVE_READ_SECONDS + 1
    with pytest.raises(KeyboardInterrupt):
        ReadTime(_WHEEL).counted(interrupted, 1)


# A fixture per thing it watches.
@pytest.mark.parametrize(
    ("make", "name", "command"),
    [
        (_wheel, _WHEEL, ["wheel", "--offline"]),
        (_wheel, _WHEEL, ["embed-wheel", "--offline"]),
        (_tar, "demo-1.0.tar.gz", ["project", "--offline"]),
        (_zip_sdist, "demo-1.0.zip", ["project", "--offline"]),
    ],
    ids=["wheel", "embed-wheel", "tar", "zip"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_an_archive_over_the_limit_makes_no_sbom(
    make: Callable[[Path], Path],
    name: str,
    command: list[str],
    clock: _Clock,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source = make(tmp_path / name)
    before = source.read_bytes()
    monkeypatch.chdir(tmp_path)
    clock.step = ARCHIVE_READ_SECONDS + 1
    monkeypatch.setattr("sys.argv", ["loom", command[0], name, *command[1:]])
    assert main() == 1
    err = capsys.readouterr().err
    assert err.count(_LINE.format(name) + " [over-cap]") == 1
    assert source.read_bytes() == before
    assert [p.name for p in tmp_path.iterdir()] == [name]


def test_usage_scan_stops_at_the_refusal(
    clock: _Clock,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Said once, not for every Python file of the wheel."""
    wheel = _wheel(tmp_path / _WHEEL, **{"demo/m.safetensors": safetensors_bytes()})
    real = ArchiveZipFile.open
    sources: list[str] = []

    def slow_source(self: ArchiveZipFile, name: zipfile.ZipInfo) -> object:
        if name.filename.endswith(".py"):
            sources.append(name.filename)
            clock.step = 200.0
        return real(self, name)

    monkeypatch.setattr(ArchiveZipFile, "open", slow_source)
    with pytest.raises(WheelRefused, match="seconds of processor time"):
        scan_wheel_for_ai_models(
            wheel, scan_usage=True, usage_hint=lambda: False, max_bytes=_MIB
        )
    assert sources == ["demo/a.py"]
    assert "processor time" not in caplog.text


def test_a_model_whose_read_passes_the_limit_is_not_warned_of(
    clock: _Clock,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The archive is refused, once; its next model is not opened."""
    models = {f"demo/{name}.safetensors": safetensors_bytes() for name in "mn"}
    wheel = _wheel(tmp_path / _WHEEL, **models)
    begun: list[str] = []

    def slow(fmt: object) -> None:
        begun.append(str(fmt))
        clock.step = ARCHIVE_READ_SECONDS + 1

    monkeypatch.setattr(_model_file_read, "require_library", slow)
    with pytest.raises(WheelRefused, match="seconds of processor time"):
        scan_wheel_for_ai_models(
            wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=_MIB
        )
    assert len(begun) == 1
    assert not caplog.records


def _members(path: Path) -> Iterator[tuple[str, int]]:
    with CheckedTarFile.open(path, "r:*") as archive:
        for member in archive:
            yield member.name, member.size


@pytest.fixture(name="amounts")
def _amounts(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, int]]:
    """Each measured call, by name, with its size or place."""
    calls: list[tuple[str, int]] = []
    real = ReadTime.counted

    def counted(self: ReadTime, read: Callable[[int], Any], amount: int) -> Any:
        calls.append((read.__name__, amount))
        return real(self, read, amount)

    monkeypatch.setattr(ReadTime, "counted", counted)
    return calls


@pytest.mark.parametrize("mode", ["w", "w:gz", "w:bz2", "w:xz"])
def test_a_tar_is_read_and_passed_over_in_pieces(
    mode: str, clock: _Clock, amounts: list[tuple[str, int]], tmp_path: Path
) -> None:
    """At most 1 MiB between two looks at the time, back to the start too; the
    limit ends the listing within a member of 5 MiB."""
    path = _tar(tmp_path / "demo-1.0.tar", mode, 5 * _MIB)
    assert [size for _, size in _members(path)] == [len(_META), 5 * _MIB, 1]
    places = [0, *(at for call, at in amounts if call == "seek")]
    steps = [after - before for before, after in itertools.pairwise(places)]
    assert _MIB <= max(steps) <= _MIB + tarfile.RECORDSIZE  # a header between
    clock.step = 30.0
    with pytest.raises(CodedValueError, match="seconds of processor time"):
        list(_members(path))
    with CheckedTarFile.open(path, "r:*") as archive:
        clock.step = 0.0
        members = archive.getmembers()
        amounts.clear()
        first = archive.extractfile(members[0])  # back to the start
        assert first is not None and first.read() == _META
        assert amounts[0] == ("seek", 0)
        stream = archive.extractfile(members[1])
        assert stream is not None and stream.read() == b"a" * (5 * _MIB)
        assert max(size for call, size in amounts if call == "read") <= _MIB


def test_a_tar_that_ends_within_a_member_ends_the_listing(tmp_path: Path) -> None:
    whole = _tar(tmp_path / "whole.tar", "w", 3 * _MIB).read_bytes()
    path = tmp_path / "demo-1.0.tar.gz"
    path.write_bytes(gzip.compress(whole[: 2 * _MIB], mtime=0))
    with pytest.raises(tarfile.ReadError, match="unexpected end of data"):
        list(_members(path))


def test_a_refusal_taken_for_a_bad_member_still_refuses(
    clock: _Clock, tmp_path: Path
) -> None:
    """What reads a member may take any error for one of that member: the end of
    the ``with`` block refuses; another error there is left as it is."""
    clock.step = ARCHIVE_READ_SECONDS + 1
    wheel = _wheel(tmp_path / _WHEEL)
    sdist = _tar(tmp_path / "demo-1.0.tar.gz")

    def read_zip(error: Exception | None) -> None:
        with ArchiveZipFile(wheel) as archive:
            with pytest.raises(WheelRefused):
                archive.read("demo/a.py")
            if error is not None:
                raise error

    def read_tar(error: Exception | None) -> None:
        clock.step = 0.0
        with CheckedTarFile.open(sdist, "r:*") as archive:
            clock.step = ARCHIVE_READ_SECONDS + 1
            with pytest.raises(CodedValueError):
                archive.getmembers()
            if error is not None:
                raise error

    for read in (read_zip, read_tar):
        with pytest.raises(CodedValueError, match="seconds of processor time"):
            read(None)
        with pytest.raises(KeyError, match="mine"):
            read(KeyError("mine"))


def test_a_member_is_read_in_pieces_and_closed(
    amounts: list[tuple[str, int]], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """At most 64 KiB between two looks at the time, whatever is asked for."""
    inner: list[Any] = []
    real = zipfile.ZipFile.open

    def opened(*args: Any, **kwargs: Any) -> Any:
        inner.append(real(*args, **kwargs))
        return inner[-1]

    monkeypatch.setattr(zipfile.ZipFile, "open", opened)
    wheel = _wheel(tmp_path / _WHEEL, big=b"x" * _MIB)
    inner.clear()  # what wrote it
    with ArchiveZipFile(wheel) as archive, archive.open("big") as member:
        assert member.read(_MIB) == b"x" * _MIB
        assert member.read() == b""
    assert max(size for _, size in amounts) == 64 * 1024
    assert member.closed and [stream.closed for stream in inner] == [True]


def test_each_opening_has_its_own_time(clock: _Clock, tmp_path: Path) -> None:
    clock.step = 50.0
    wheel = _wheel(tmp_path / _WHEEL)
    for _ in range(3):
        with ArchiveZipFile(wheel) as archive, archive.open("demo/a.py") as member:
            assert member.read(3) == b"imp"


def test_a_read_in_another_thread_is_measured_there(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each thread has a processor time of its own: both looks at it are in the
    thread that reads."""
    seen: list[int] = []

    def look() -> float:
        seen.append(threading.get_ident())
        return 0.0

    monkeypatch.setattr(archive_read_time, "thread_time", look)
    got: list[bytes] = []
    with ArchiveZipFile(_wheel(tmp_path / _WHEEL)) as archive:
        reader = threading.Thread(target=lambda: got.append(archive.read("demo/a.py")))
        reader.start()
        ident = reader.ident
        reader.join(timeout=30)
    assert got == [b"import onnx\n"]
    assert set(seen) == {ident}


def test_a_built_wheel_over_the_limit_is_left_whole(
    clock: _Clock,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """No file of it is taken, and its directory is removed: the files are then
    found without a build."""
    wheel = _wheel(tmp_path / _WHEEL)
    made: list[Path] = []
    real = registered_temp_dir

    def registered(*args: Any, **kwargs: Any) -> Any:
        directory, remove = real(*args, **kwargs)
        made.append(directory)
        return directory, remove

    module = _models_wheel_build_and_read
    monkeypatch.setattr(module, "registered_temp_dir", registered)
    monkeypatch.setattr(module, "run_build_subprocess", lambda *_a, **_k: wheel)
    clock.step = 50.0  # the third read is over the limit
    assert module.build_and_read_wheel(tmp_path, isolated=True, timeout=9) is None
    (warning,) = [r.getMessage() for r in caplog.records if r.levelname == "WARNING"]
    assert _LINE.format(_WHEEL) in warning
    assert made and not made[0].exists()
