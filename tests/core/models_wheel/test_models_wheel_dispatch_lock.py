# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for get_wheel_files()'s discovery-lock concurrency behaviour
(``_DiscoveryLock``'s reader/writer split and writer-priority guarantee).

See also: tests/core/models_wheel/test_models_wheel_dispatch.py for
backend-routing and fallback-warning tests -- split out of that file once
it crossed the ~400-500 line soft limit; this half shares
:mod:`tests.build_and_read_shared`'s ``make_backend_project`` helper
rather than duplicating it.
"""

import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.core._models_wheel_lock import _DiscoveryLock
from pitloom.core._models_wheel_types import IncludedFile
from pitloom.core._project_code import ProjectCode
from pitloom.core.build_options import BuildOptions
from pitloom.core.internal_error import InternalError
from pitloom.core.models import get_wheel_files
from tests.build_and_read_shared import BUILD_AND_READ, make_backend_project


def test_discovery_lock_write_rejects_reentrant_write_by_same_thread() -> None:
    """A writer backend's discover() (or third-party code it runs, e.g.
    importing a target project's setup.py) that calls back into file
    discovery on the same thread while holding the write lock fails with
    InternalError instead of deadlocking on itself."""
    lock = _DiscoveryLock()
    with lock.write():
        with pytest.raises(InternalError, match="re-entrantly"):
            with lock.write():
                pass


def test_discovery_lock_write_rejects_reentrant_read_by_same_thread() -> None:
    """The write-then-read half of the reentrancy hazard: a thread holding
    the write lock that calls back into discovery through a *reader* backend
    (Hatchling/Poetry/Flit) also fails with InternalError instead of
    deadlocking (only that thread could release the lock)."""
    lock = _DiscoveryLock()
    with lock.write():
        with pytest.raises(InternalError, match="re-entrantly"):
            with lock.read():
                pass


def test_discovery_lock_write_still_works_after_release() -> None:
    """Guards against the reentrancy check leaving stale state: after a
    write() block completes normally, a fresh write() from the same
    thread must succeed, not be mistaken for a re-entrant call."""
    lock = _DiscoveryLock()
    with lock.write():
        pass
    with lock.write():
        pass  # must not raise


def test_get_wheel_files_backend_discovery_is_serialized(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two concurrent ``get_wheel_files()`` calls (e.g. a setuptools
    discovery, which process-wide ``os.chdir()``s for its duration, racing a
    Hatchling discovery in another thread) never overlap: both backend
    discoverers funnel through one shared lock in the facade."""
    make_backend_project(tmp_path, "setuptools.build_meta")

    concurrent_calls = 0
    max_concurrent = 0
    lock = threading.Lock()

    def _slow_discover(
        project_dir: Path,
        *,
        pyproject_data: dict[str, object] | None = None,
        code: ProjectCode = ProjectCode.LEFT_OUT,
    ) -> list[IncludedFile]:
        nonlocal concurrent_calls, max_concurrent
        del project_dir, pyproject_data, code
        with lock:
            concurrent_calls += 1
            max_concurrent = max(max_concurrent, concurrent_calls)
        time.sleep(0.05)
        with lock:
            concurrent_calls -= 1
        return []

    monkeypatch.setattr(
        "pitloom.core._models_wheel_setuptools.discover", _slow_discover
    )

    threads = [
        threading.Thread(target=get_wheel_files, args=(tmp_path,)) for _ in range(4)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert max_concurrent == 1


def test_get_wheel_files_hatchling_discovery_is_not_serialized(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Concurrent ``get_wheel_files()`` calls that both resolve to Hatchling
    (no chdir involved) do NOT serialise against each other; only a
    concurrent setuptools (write-mode) call needs exclusive access. Guards
    the discovery lock's read/write split."""
    concurrent_calls = 0
    max_concurrent = 0
    lock = threading.Lock()
    overlapped = threading.Event()

    def _slow_discover(project_dir: Path, **_: object) -> list[IncludedFile]:
        nonlocal concurrent_calls, max_concurrent
        del project_dir
        with lock:
            concurrent_calls += 1
            max_concurrent = max(max_concurrent, concurrent_calls)
            if concurrent_calls > 1:
                overlapped.set()
        # Wait for the overlap itself, never a fixed sleep: a loaded runner
        # may start the threads further apart than any fixed time. A real
        # serialisation never overlaps, so the wait times out and the
        # assertion below fails.
        overlapped.wait(10)
        with lock:
            concurrent_calls -= 1
        return []

    monkeypatch.setattr("pitloom.core._models_wheel_hatchling.discover", _slow_discover)

    threads = [
        threading.Thread(target=get_wheel_files, args=(tmp_path,)) for _ in range(4)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert max_concurrent > 1


def test_get_wheel_files_poetry_discovery_is_not_serialized(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Poetry's discoverer never touches cwd (poetry-core's
    ``find_files_to_add()`` doesn't chdir), so it is a "reader" like
    Hatchling's: concurrent ``get_wheel_files()`` calls that both resolve to
    Poetry do NOT serialise. Guards against the lock defaulting every
    non-setuptools backend to setuptools' exclusive write mode."""
    make_backend_project(tmp_path, "poetry.core.masonry.api")

    concurrent_calls = 0
    max_concurrent = 0
    lock = threading.Lock()
    overlapped = threading.Event()

    def _slow_discover(
        project_dir: Path,
        *,
        pyproject_data: dict[str, object] | None = None,
        code: ProjectCode = ProjectCode.LEFT_OUT,
    ) -> list[IncludedFile]:
        nonlocal concurrent_calls, max_concurrent
        del project_dir, pyproject_data, code
        with lock:
            concurrent_calls += 1
            max_concurrent = max(max_concurrent, concurrent_calls)
            if concurrent_calls > 1:
                overlapped.set()
        # Wait for the overlap itself, never a fixed sleep: a loaded runner
        # may start the threads further apart than any fixed time. A real
        # serialisation never overlaps, so the wait times out and the
        # assertion below fails.
        overlapped.wait(10)
        with lock:
            concurrent_calls -= 1
        return []

    monkeypatch.setattr("pitloom.core._models_wheel_poetry.discover", _slow_discover)

    threads = [
        threading.Thread(target=get_wheel_files, args=(tmp_path,)) for _ in range(4)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert max_concurrent > 1


def test_get_wheel_files_build_and_read_does_not_block_or_get_blocked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A slow, mocked build-and-read call (``--allow-build``) is NOT
    serialised against a concurrent setuptools (write-mode) discovery call in
    either direction, as ``_DiscoveryLock``'s docstring documents:
    build-and-read touches no process-wide mutable state (the real build runs
    in a subprocess with its own cwd), so it does not go through
    ``_DISCOVERY_LOCK``. Routing it through the lock would show
    max_concurrent dropping back to 1."""
    uv_build_dir = tmp_path / "uv_build_proj"
    uv_build_dir.mkdir()
    (uv_build_dir / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["uv_build"]\nbuild-backend = "uv_build"\n\n'
        '[project]\nname = "pkg"\nversion = "1.0.0"\n',
        encoding="utf-8",
    )
    setuptools_dir = tmp_path / "setuptools_proj"
    setuptools_dir.mkdir()
    make_backend_project(setuptools_dir, "setuptools.build_meta")

    # A deterministic Event-based rendezvous, not a fixed time.sleep()
    # race: each side signals "I've entered" and then waits (bounded)
    # for the *other* side to have entered too before proceeding, so the
    # test proves real concurrency regardless of OS thread-scheduling
    # latency (a sleep-overlap version would read max_concurrent as 1 when
    # thread start latency exceeds the sleep window). The sibling starvation
    # test below uses the same Event-based reasoning.
    #
    # The two "_saw_" events (not a bare assert inside the thread target)
    # are what actually let this test fail correctly: an AssertionError
    # raised inside a threading.Thread's target is swallowed by the
    # thread machinery and never propagates to t.join() in the main
    # thread, so asserting in here would silently no-op a real failure.
    # Recording success into an Event and asserting on it after every
    # thread has joined (below) is the pattern this file's starvation test
    # also uses.
    build_and_read_entered = threading.Event()
    writer_entered = threading.Event()
    build_and_read_saw_writer = threading.Event()
    writer_saw_build_and_read = threading.Event()

    def _slow_build_and_read(
        project_dir: Path, *, isolated: bool = True, timeout: int = 1200
    ) -> tuple[list[IncludedFile], Callable[[], None]]:
        del project_dir, isolated, timeout
        build_and_read_entered.set()
        if writer_entered.wait(timeout=5):
            build_and_read_saw_writer.set()
        return [], lambda: None

    def _slow_writer(
        project_dir: Path,
        *,
        pyproject_data: dict[str, object] | None = None,
        code: ProjectCode = ProjectCode.LEFT_OUT,
    ) -> list[IncludedFile]:
        del project_dir, pyproject_data, code
        writer_entered.set()
        if build_and_read_entered.wait(timeout=5):
            writer_saw_build_and_read.set()
        return []

    monkeypatch.setattr(BUILD_AND_READ, _slow_build_and_read)
    monkeypatch.setattr("pitloom.core._models_wheel_setuptools.discover", _slow_writer)

    threads = [
        threading.Thread(
            target=get_wheel_files,
            args=(uv_build_dir,),
            kwargs={"build_options": BuildOptions(allow=True)},
        ),
        threading.Thread(target=get_wheel_files, args=(setuptools_dir,)),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert build_and_read_saw_writer.is_set(), (
        "build-and-read never observed the writer running concurrently "
        "-- build-and-read is blocking on (or being blocked by) the "
        "discovery lock"
    )
    assert writer_saw_build_and_read.is_set(), (
        "the writer never observed build-and-read running concurrently "
        "-- the writer is blocking on (or being blocked by) the "
        "discovery lock"
    )


def test_get_wheel_files_writer_not_starved_by_continuous_readers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The discovery lock is writer-priority: once a setuptools (write-mode)
    call announces itself, new Hatchling (read-mode) calls stop being
    admitted ahead of it, so it waits only for readers already in flight,
    never for a continuous stream of new ones. Under a plain
    reader-preference lock a *pool* of overlapping readers keeps the reader
    count above zero and would starve the writer forever (a single
    sequential caller is not enough: it leaves gaps where the count hits
    zero)."""
    make_backend_project(tmp_path, "setuptools.build_meta")
    hatchling_dir = tmp_path.parent / "hatchling_proj_starvation"
    hatchling_dir.mkdir()

    release_first_reader = threading.Event()
    writer_done = threading.Event()
    stop_spamming = threading.Event()

    def _held_reader(project_dir: Path, **_: object) -> list[IncludedFile]:
        del project_dir
        release_first_reader.wait(timeout=5)
        return []

    def _quick_reader(project_dir: Path, **_: object) -> list[IncludedFile]:
        del project_dir
        time.sleep(0.005)
        return []

    def _writer(
        project_dir: Path,
        *,
        pyproject_data: dict[str, object] | None = None,
        code: ProjectCode = ProjectCode.LEFT_OUT,
    ) -> list[IncludedFile]:
        del project_dir, pyproject_data, code
        writer_done.set()
        return []

    monkeypatch.setattr("pitloom.core._models_wheel_setuptools.discover", _writer)
    monkeypatch.setattr("pitloom.core._models_wheel_hatchling.discover", _held_reader)

    first_reader = threading.Thread(target=get_wheel_files, args=(hatchling_dir,))
    first_reader.start()
    time.sleep(0.05)  # let it register as an already-in-flight reader

    writer_thread = threading.Thread(target=get_wheel_files, args=(tmp_path,))
    writer_thread.start()
    time.sleep(0.05)  # let the writer register as waiting

    monkeypatch.setattr("pitloom.core._models_wheel_hatchling.discover", _quick_reader)

    def _spam() -> None:
        while not stop_spamming.is_set():
            get_wheel_files(hatchling_dir)

    # A *pool* of overlapping spammers, not just one -- with only one
    # sequential caller, the reader count has a gap between each of its
    # own calls where it can transiently hit zero, giving the writer a
    # lucky chance to slip in even under a reader-preference lock, which
    # this test guards against.
    spammers = [threading.Thread(target=_spam) for _ in range(16)]
    for t in spammers:
        t.start()
    time.sleep(0.05)  # let spamming ramp up before releasing the first reader

    release_first_reader.set()
    starved = not writer_done.wait(timeout=2)
    stop_spamming.set()

    for t in spammers:
        t.join(timeout=5)
    first_reader.join(timeout=5)
    writer_thread.join(timeout=5)

    assert not starved, "writer starved by continuously arriving readers"
