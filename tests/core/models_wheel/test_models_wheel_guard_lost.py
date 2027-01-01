# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""No module of a Git URL's clone runs once the check of the block is gone:
Python removes a profile hook that raises, and an installed plugin may catch
what was raised and go on.

See also: :mod:`tests.core.models_wheel.test_models_wheel_guard` (the cap),
:mod:`tests.core.models_wheel.test_models_wheel_clone_refused` (one stop).
"""

from __future__ import annotations

import importlib
import runpy
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom.core import _models_wheel_guard as guard
from pitloom.core._models_wheel_types import CloneCodeRefusedError
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.discovery_limit import DiscoveryTimeoutError

pytestmark = pytest.mark.platform


@pytest.fixture(name="root")
def _root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A clone on the import path; its module writes ``RAN`` beside it."""
    root = (tmp_path / "clone").resolve()
    root.mkdir()
    code = f"open({str(tmp_path / 'RAN')!r}, 'w').close()\n"
    (root / "clonemod.py").write_text(code, encoding="utf-8")
    monkeypatch.syspath_prepend(str(root))
    monkeypatch.chdir(root)
    return root


def _module() -> None:
    importlib.import_module("clonemod")


def _program() -> None:
    subprocess.run([sys.executable, "-c", ""], check=False)


def _swallow(what: Callable[[], object]) -> list[str]:
    """What an installed plugin that catches everything catches of *what*."""
    try:
        what()
    except BaseException as exc:  # pylint: disable=broad-exception-caught
        return [type(exc).__name__]
    return []


def _own_error() -> None:
    """The hook's own, on every system: it cannot read this ``cwd``."""
    not_a_path: Any = 5
    subprocess.run(["git"], cwd=not_a_path, check=False)


def _deep() -> None:
    _deep()


def _past_the_cap() -> None:
    # pylint: disable-next=protected-access
    vars(guard._ACTIVE.deadline)["_until"] = -1.0
    len("")


@pytest.mark.parametrize("then", [_module, _program, None])
@pytest.mark.parametrize(
    ("first", "raised", "expected", "said"),
    [
        (_module, "_CloneCode", CloneCodeRefusedError, "is not run"),
        (_own_error, "TypeError", CloneCodeRefusedError, "check that runs no code"),
        (_deep, "RecursionError", CloneCodeRefusedError, "check that runs no code"),
        (_past_the_cap, "_Expired", DiscoveryTimeoutError, "after"),
    ],
    ids=["module", "own-error", "recursion", "cap"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_check_that_is_gone_ends_the_block(
    tmp_path: Path,
    root: Path,
    first: Callable[[], None],
    raised: str,
    expected: type[Exception],
    said: str,
    then: Callable[[], None] | None,
) -> None:
    caught: list[str] = []
    with reading_remote_clone(str(root)), pytest.raises(expected, match=said):
        with guard.discovery_deadline(root):
            caught += _swallow(first)
            if then is not None:
                caught += _swallow(then)
    assert caught == [raised, *(["_CloneCode"] if then else [])]
    assert not (tmp_path / "RAN").exists()
    assert sys.getprofile() is None
    _program()  # This thread, and the next block, run as before.
    with reading_remote_clone(str(root)), guard.discovery_deadline(root):
        importlib.reload(importlib.import_module("colorsys"))


@pytest.mark.parametrize("raised", [KeyError("own"), None], ids=["own-error", "stop"])
def test_what_leaves_a_block_without_its_check(
    root: Path, raised: Exception | None
) -> None:
    """An error of the block stays that; a stop of the audit hook is one."""
    expected = KeyError if raised else CloneCodeRefusedError
    with reading_remote_clone(str(root)), pytest.raises(expected):
        with guard.discovery_deadline(root):
            _swallow(_own_error)
            if raised:
                raise raised
            _module()


def test_a_block_within_does_not_clear_the_stop(tmp_path: Path, root: Path) -> None:
    with reading_remote_clone(str(root)), pytest.raises(CloneCodeRefusedError):
        with guard.discovery_deadline(root):
            assert _swallow(_module)
            with guard.discovery_deadline(root):
                pass
            assert _swallow(_module)
    assert not (tmp_path / "RAN").exists()


@pytest.mark.parametrize("name", ["clonemod.py", "./clonemod.py"])
def test_a_file_named_from_the_working_directory_is_stopped(
    tmp_path: Path, root: Path, name: str
) -> None:
    with reading_remote_clone(str(root)), pytest.raises(CloneCodeRefusedError):
        with guard.discovery_deadline(root):
            runpy.run_path(name)
    assert not (tmp_path / "RAN").exists()


@pytest.mark.parametrize("where", ["enter", "exit"])
def test_an_interrupted_block_leaves_the_thread_as_it_was(
    root: Path, monkeypatch: pytest.MonkeyPatch, where: str
) -> None:
    """Ctrl-C as the hook is put in place, or taken off."""
    real = sys.setprofile
    interrupted: list[bool] = []

    def setprofile(hook: object) -> None:
        real(hook)  # type: ignore[arg-type]
        if (hook is None) is (where == "exit") and not interrupted:
            interrupted.append(True)
            raise KeyboardInterrupt

    fake = SimpleNamespace(**{**vars(sys), "setprofile": setprofile})
    monkeypatch.setattr(guard, "sys", fake)
    with reading_remote_clone(str(root)), pytest.raises(KeyboardInterrupt):
        with guard.discovery_deadline(root):
            pass
    assert interrupted and sys.getprofile() is None
    # pylint: disable-next=protected-access
    assert guard._ACTIVE.deadline is None


def test_the_audit_hook_refuses_a_start_in_a_block_without_its_check(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Called here, as an audit hook is not traced; it is installed once."""
    # pylint: disable=protected-access
    added: list[object] = []
    fake = SimpleNamespace(addaudithook=added.append, getprofile=lambda: None)
    monkeypatch.setattr(guard, "sys", fake)
    guard._add_audit_hook.__wrapped__()
    assert added == [guard._refuse_unwatched]
    monkeypatch.setattr(guard, "_ACTIVE", SimpleNamespace())
    guard._refuse_unwatched("import", ())
    with reading_remote_clone(str(root)):
        guard._ACTIVE.deadline = guard._Deadline(root, "")
    guard._refuse_unwatched("open", ())
    starts = "ctypes.dlopen exec import subprocess.Popen"
    starts += " os.exec os.fork os.forkpty os.posix_spawn os.spawn os.startfile"
    for event in [*starts.split(), "os.system"]:
        with pytest.raises(guard._CloneCode):
            guard._refuse_unwatched(event, ())
    fake.getprofile = lambda: guard._ACTIVE.deadline._check
    guard._refuse_unwatched("import", ())
