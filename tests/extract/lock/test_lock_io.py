# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the lock-file loaders of :mod:`pitloom.extract.lock._lock_io`
(``load_lock_toml``/``load_lock_json``): parse failures, the size cap and
the memo.

See also: tests/extract/lock/test_common.py (the other shared helpers).
"""

# pylint: disable=protected-access

import logging
import os
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest

import pitloom.extract.lock._lock_io as lock_io
import pitloom.extract.lock.common as lock_common
from pitloom.core.given_file import FETCH_MAX_BYTES
from pitloom.extract.lock.common import load_lock_json, load_lock_toml
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import CodedValueError
from pitloom.messages.files import FILE_UNREADABLE
from pitloom.messages.lock_files import lock_file_cap
from tests._bounded import run_bounded
from tests._code_records import coded, has_parts
from tests._other_thread import TableReadTwice

pytestmark = pytest.mark.platform


def test_load_lock_toml_missing_file_returns_none() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        assert load_lock_toml(Path(tmp) / "does-not-exist.lock") is None


def test_load_lock_toml_malformed_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        lock_path = Path(tmp) / "some.lock"
        lock_path.write_text("this is not [ valid toml", encoding="utf-8")

        with caplog.at_level(logging.WARNING):
            result = load_lock_toml(lock_path)

        assert result is None
        [(code, text)] = coded(caplog)
        assert code == "lock-file-malformed"
        assert has_parts(text, "FILE=some.lock", "does not parse")


def test_load_lock_toml_valid_file_returns_data() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        lock_path = Path(tmp) / "some.lock"
        lock_path.write_text('key = "value"\n', encoding="utf-8")

        assert load_lock_toml(lock_path) == {"key": "value"}


def test_load_lock_toml_invalid_utf8_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """tomllib/tomli raise a bare ``UnicodeDecodeError`` (not
    ``TOMLDecodeError``) for invalid UTF-8: the result degrades to ``None``
    with a ``WARNING:`` and the cascade continues."""
    with tempfile.TemporaryDirectory() as tmp:
        lock_path = Path(tmp) / "some.lock"
        lock_path.write_bytes(b'name = "\xff\xfebad"\n')

        with caplog.at_level(logging.WARNING):
            result = load_lock_toml(lock_path)

        assert result is None
        [(code, text)] = coded(caplog)
        assert code == "file-unreadable/not-utf8"
        assert has_parts(text, "FILE=some.lock")


def test_load_lock_toml_second_read_of_same_file_is_cached() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        lock_path = Path(tmp) / "some.lock"
        lock_path.write_text('key = "value"\n', encoding="utf-8")

        first = load_lock_toml(lock_path)
        second = load_lock_toml(lock_path)

        assert first == {"key": "value"}
        assert second is first  # the cached dict, not a freshly-parsed one


def test_load_lock_toml_no_cache_key_skips_caching(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When the file's identity cannot be determined (e.g. a stat() race), the
    parse succeeds and is not cached."""
    monkeypatch.setattr(lock_io, "_lock_file_cache_key", lambda _path: None)
    cache_size_before = len(lock_io._LOCK_FILE_CACHE)
    with tempfile.TemporaryDirectory() as tmp:
        lock_path = Path(tmp) / "some.lock"
        lock_path.write_text('key = "value"\n', encoding="utf-8")

        assert load_lock_toml(lock_path) == {"key": "value"}
        assert len(lock_io._LOCK_FILE_CACHE) == cache_size_before


def test_load_lock_json_second_read_of_same_file_is_cached() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        lock_path = Path(tmp) / "some.json"
        lock_path.write_text('{"key": "value"}', encoding="utf-8")

        first = load_lock_json(lock_path)
        second = load_lock_json(lock_path)

        assert first == {"key": "value"}
        assert second is first


def test_load_lock_json_no_cache_key_skips_caching(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lock_io, "_lock_file_cache_key", lambda _path: None)
    cache_size_before = len(lock_io._LOCK_FILE_CACHE)
    with tempfile.TemporaryDirectory() as tmp:
        lock_path = Path(tmp) / "some.json"
        lock_path.write_text('{"key": "value"}', encoding="utf-8")

        assert load_lock_json(lock_path) == {"key": "value"}
        assert len(lock_io._LOCK_FILE_CACHE) == cache_size_before


def test_load_lock_json_invalid_utf8_returns_none_and_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Invalid UTF-8 in text mode raises a bare ``UnicodeDecodeError`` (not
    ``json.JSONDecodeError``): the result degrades to ``None`` with a
    ``WARNING:`` and the cascade continues."""
    with tempfile.TemporaryDirectory() as tmp:
        lock_path = Path(tmp) / "some.json"
        lock_path.write_bytes(b'{"name": "\xff\xfebad"}')

        with caplog.at_level(logging.WARNING):
            result = load_lock_json(lock_path)

        assert result is None
        [(code, text)] = coded(caplog)
        assert code == "file-unreadable/not-utf8"
        assert has_parts(text, "FILE=some.json")


_LOADERS = pytest.mark.parametrize(
    "loader", [load_lock_toml, load_lock_json], ids=["toml", "json"]
)


@pytest.mark.parametrize(
    ("loader", "make"),
    [
        (load_lock_toml, lambda n: b"a=" + b"[" * n + b"]" * n),
        (load_lock_toml, lambda n: b"a=" + b"{a=" * n + b"1" + b"}" * n),
        (load_lock_json, lambda n: b"[" * n + b"]" * n),
        (load_lock_json, lambda n: b'{"a":' * n + b"1" + b"}" * n),
    ],
    ids=["toml-array", "toml-inline-table", "json-array", "json-object"],
)
def test_deeply_nested_lock_file_never_aborts(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    loader: Callable[[Path], object],
    make: Callable[[int], bytes],
) -> None:
    """Whatever the interpreter does with nesting past its recursion limit
    (the C JSON scanner's limit differs by Python version), the loader
    returns: ``None`` after at most one warning, or the parsed object. The
    ``RecursionError`` path itself is pinned by the next test."""
    lock_path = tmp_path / "some.lock"
    lock_path.write_bytes(make(max(2 * sys.getrecursionlimit(), 100_000)))
    with caplog.at_level(logging.WARNING):
        result = loader(lock_path)
    assert len(caplog.messages) == (result is None)


@_LOADERS
@pytest.mark.parametrize(
    ("error", "said"),
    [(MemoryError, "MemoryError"), (RecursionError, "nested too deeply")],
)
def test_a_parser_resource_error_is_a_bad_file(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    loader: Callable[[Path], object],
    error: type[BaseException],
    said: str,
) -> None:
    """Raised by the parser itself (so the same on every Python version)."""

    def _fails(_raw: bytes) -> object:
        raise error

    monkeypatch.setattr(lock_io, "load_toml_bytes", _fails)
    monkeypatch.setattr(lock_io, "json", SimpleNamespace(loads=_fails))
    lock_path = tmp_path / "some.lock"
    lock_path.write_text("{}", encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        assert loader(lock_path) is None
    [(code, text)] = coded(caplog)
    assert code == "lock-file-malformed"
    assert has_parts(text, "FILE=some.lock", said)


@_LOADERS
def test_a_lock_file_the_system_refuses_is_said_once_without_its_path(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    loader: Callable[[Path], object],
) -> None:
    """``file-unreadable``, named by the file's name, with the system's
    description, never its text (the absolute path); a pin reader and its
    hash companion read one file: said once, the repeat at ``DEBUG``."""

    def _denied(path: Path) -> bytes:
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(lock_io, "read_lock_bytes", _denied)
    lock_path = tmp_path / "uv.lock"
    lock_path.write_text("{}", encoding="utf-8")
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        assert loader(lock_path) is None
        assert loader(lock_path) is None
    said = [r for r in caplog.records if r.name == lock_io.log.name]
    assert [r.levelno for r in said] == [logging.WARNING, logging.DEBUG]
    assert said[0].getMessage() == (
        "FILE=uv.lock: could not read for dependency pins; Permission denied"
    )
    assert getattr(said[0], CODE_ATTR) == "file-unreadable"


@_LOADERS
def test_a_lock_file_gone_since_its_stat_is_quiet(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    loader: Callable[[Path], object],
) -> None:
    """Absent is quiet whatever errno says so (here a parent that is a
    file): no ``file-unreadable``."""

    def _gone(path: Path) -> bytes:
        raise NotADirectoryError(20, "Not a directory", str(path))

    monkeypatch.setattr(lock_io, "read_lock_bytes", _gone)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        assert loader(tmp_path / "uv.lock") is None
    assert not caplog.records


@_LOADERS
def test_lock_file_over_the_size_cap_is_not_parsed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, loader: Callable[[Path], object]
) -> None:
    """One byte over the cap (a sparse file): one ``WARNING:``, no parse."""
    lock_path = tmp_path / "some.lock"
    with lock_path.open("wb") as handle:
        handle.truncate(FETCH_MAX_BYTES + 1)
    with caplog.at_level(logging.WARNING):
        assert loader(lock_path) is None
    [(code, text)] = coded(caplog)
    assert code == "over-cap"
    assert has_parts(text, "FILE=some.lock", "no dependency pins read")
    assert str(lock_path.parent) not in text


@_LOADERS
def test_directory_is_not_a_lock_file(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, loader: Callable[[Path], object]
) -> None:
    with caplog.at_level(logging.WARNING):
        assert loader(tmp_path) is None
    [(code, text)] = coded(caplog)
    assert code == "file-unreadable"
    assert has_parts(text, f"FILE={tmp_path.name}", "not a regular file")


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="needs POSIX FIFOs")
@_LOADERS
def test_fifo_is_refused_without_blocking(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, loader: Callable[[Path], object]
) -> None:
    """A FIFO reports size 0 and would block the open forever."""
    fifo = tmp_path / "pylock.toml"
    os.mkfifo(fifo)
    with caplog.at_level(logging.WARNING):
        result = run_bounded(lambda: loader(fifo))
    assert result is None
    assert [code for code, _text in coded(caplog)] == ["file-unreadable"]
    assert "not a regular file" in caplog.text


def test_lock_file_cache_keeps_the_two_most_recent_files(tmp_path: Path) -> None:
    """The memo is bounded (the pin pass, then the hash pass): the least
    recently used file is dropped first."""
    lock_io._LOCK_FILE_CACHE.clear()
    paths = [tmp_path / f"{i}.toml" for i in range(3)]
    for path in paths:
        path.write_text("a = 1\n", encoding="utf-8")
    first, second, third = paths
    load_lock_toml(first)
    load_lock_toml(second)
    load_lock_toml(first)  # first is now the most recent
    load_lock_toml(first)  # read again: second is still kept
    assert [key[0] for key in lock_io._LOCK_FILE_CACHE] == [second, first]
    load_lock_toml(third)
    assert [key[0] for key in lock_io._LOCK_FILE_CACHE] == [first, third]
    lock_io._LOCK_FILE_CACHE.clear()


def test_a_file_another_thread_drops_from_the_cache_is_still_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two more files read between the look at the cache and the take from
    it: the first one's data is no longer there to take."""
    paths = [tmp_path / f"{name}.lock" for name in ("first", "second", "third")]
    for number, path in enumerate(paths):
        path.write_bytes(b"n = %d\n" % number)
    cache = TableReadTwice()
    monkeypatch.setattr(lock_io, "_LOCK_FILE_CACHE", cache)
    cache[lock_io._lock_file_cache_key(paths[0])] = {"n": 0}
    cache.let_in(lambda: [load_lock_toml(path) for path in paths[1:]])
    assert load_lock_toml(paths[0]) == {"n": 0}
    assert cache.others() == [{"n": 1}, {"n": 2}]


def test_a_file_is_kept_while_another_thread_keeps_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The other's file is kept as this one looks for the oldest to drop."""
    paths = [tmp_path / f"{number}.lock" for number in range(4)]
    for number, path in enumerate(paths):
        path.write_bytes(b"n = %d\n" % number)
    cache = TableReadTwice()
    monkeypatch.setattr(lock_io, "_LOCK_FILE_CACHE", cache)
    cache.update((lock_io._lock_file_cache_key(path), {}) for path in paths[:2])
    before = list(cache)

    def parse(_raw: bytes) -> object:
        cache.let_in(lambda: load_lock_toml(paths[3]))
        return {"n": 2}

    assert lock_io._load_lock(paths[2], parse) == {"n": 2}
    assert cache.others() == {"n": 3}
    assert list(cache) == before  # what a thread may be reading never changes
    assert len(lock_io._LOCK_FILE_CACHE) == 2


@_LOADERS
def test_a_directory_is_refused_before_it_is_opened(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    loader: Callable[[Path], object],
) -> None:
    """Windows cannot ``os.open`` a directory (``EACCES``): the type is
    checked first, so the message is the same everywhere."""

    def _cannot_open(*_args: object, **_kwargs: object) -> int:
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(os, "open", _cannot_open)
    with caplog.at_level(logging.WARNING):
        assert loader(tmp_path) is None
    [(code, text)] = coded(caplog)
    assert code == "file-unreadable"
    assert has_parts(text, f"FILE={tmp_path.name}", "not a regular file")


def test_the_lock_file_is_opened_binary_and_without_blocking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``O_BINARY`` (Windows: no CRLF or Ctrl-Z handling) and ``O_NONBLOCK``
    are in the open flags where the platform has them."""
    monkeypatch.setattr(os, "O_BINARY", 0x8000, raising=False)
    monkeypatch.setattr(os, "O_NONBLOCK", 0x800, raising=False)
    seen: list[int] = []
    real_open = os.open

    def _spy(path: object, flags: int, *args: object) -> int:
        seen.append(flags)
        return real_open(path, flags & ~0x8000, *args)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "open", _spy)
    lock_path = tmp_path / "a.toml"
    lock_path.write_bytes(b"a = 1\r\n")
    assert lock_common.read_lock_bytes(lock_path) == b"a = 1\r\n"
    assert seen and seen[0] & 0x8000 and seen[0] & 0x800


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cannot open a directory")
def test_a_file_swapped_for_a_directory_after_the_check_is_refused_and_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The descriptor's own type is checked after the open (the path may have
    changed since the first ``stat``); a refusal closes the descriptor."""
    regular = tmp_path / "a.toml"
    regular.write_text("a = 1\n", encoding="utf-8")
    swapped = tmp_path / "swapped"
    swapped.mkdir()
    real_stat, real_open, real_close = os.stat, os.open, os.close
    opened: list[int] = []
    closed: list[int] = []

    def _stat(path: object, *args: object, **kwargs: object) -> os.stat_result:
        target = regular if path == swapped else path
        return real_stat(target, *args, **kwargs)  # type: ignore[arg-type]

    def _open(path: object, flags: int, *args: object) -> int:
        descriptor = real_open(path, flags, *args)  # type: ignore[arg-type]
        opened.append(descriptor)
        return descriptor

    def _close(descriptor: int) -> None:
        closed.append(descriptor)
        real_close(descriptor)

    monkeypatch.setattr(os, "stat", _stat)
    monkeypatch.setattr(os, "open", _open)
    monkeypatch.setattr(os, "close", _close)
    with pytest.raises(ValueError, match="not a regular file"):
        lock_common.read_lock_bytes(swapped)
    assert opened and closed == opened


def test_the_refusal_is_chosen_by_its_cap_never_by_its_text(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A refusal without a cap is ``file-unreadable`` whatever its text says;
    one with a cap is ``over-cap``."""
    lock_path = tmp_path / "uv.lock"
    with caplog.at_level(logging.WARNING):
        lock_io.warn_unreadable_lock_file(
            lock_path, lock_io.LockFileRefusedError("over 10 bytes")
        )
        lock_io.warn_unreadable_lock_file(
            lock_path,
            lock_io.LockFileRefusedError("not a regular file", cap=lock_file_cap(10)),
        )
    assert [code for code, _text in coded(caplog)] == ["file-unreadable", "over-cap"]


@_LOADERS
def test_a_coded_parser_error_keeps_its_code(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    loader: Callable[[Path], object],
) -> None:
    """A parser that says a catalogued message of its own is relayed with
    that code (a ``WARNING`` line of the same text), not as
    ``lock-file-malformed``."""

    def _coded(_raw: bytes) -> object:
        raise CodedValueError(
            FILE_UNREADABLE, file="a.lock", use="for dependency pins", failure=OSError()
        )

    monkeypatch.setattr(lock_io, "load_toml_bytes", _coded)
    monkeypatch.setattr(lock_io, "json", SimpleNamespace(loads=_coded))
    lock_path = tmp_path / "some.lock"
    lock_path.write_text("{}", encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        assert loader(lock_path) is None
    assert [code for code, _text in coded(caplog)] == ["file-unreadable"]
