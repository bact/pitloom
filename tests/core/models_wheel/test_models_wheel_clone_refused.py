# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A module of a Git URL's clone is stopped before it runs, whatever led to
it: here the rules that leave settings out are switched off.

See also: :mod:`tests.core.models_wheel.test_models_wheel_clone_code` (the
rules), :mod:`tests.core.models_wheel.test_models_wheel_guard` (the cap).
"""

from __future__ import annotations

import _imp
import importlib
import importlib.machinery
import importlib.util
import logging
import marshal
import py_compile
import shutil
import sys
import sysconfig
import time
from collections.abc import Callable
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom.core import _models_wheel_guard as guard
from pitloom.core import _models_wheel_setuptools_clone as rules
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.models import get_wheel_files
from pitloom.extract.project import pdm
from tests._symlink import CAN_SYMLINK

pytestmark = pytest.mark.platform

_REFUSED = "a module of the downloaded repository is not run"


@pytest.fixture(name="root")
def _root(tmp_path: Path) -> Path:
    root = tmp_path / "clone"
    (root / "demo").mkdir(parents=True)
    (root / "demo" / "__init__.py").write_bytes(b"")
    return root


def _marking(tmp_path: Path) -> str:
    return f"open({str(tmp_path / 'RAN')!r}, 'w').close()\nv = str(1)\n"


def _source(tmp_path: Path, folder: Path) -> str:
    (folder / "mod.py").write_text(_marking(tmp_path), encoding="utf-8")
    return "demo.mod.v"


def _compiled(tmp_path: Path, folder: Path) -> str:
    """Its code names a file that is not in the clone."""
    source = tmp_path / "elsewhere.py"
    source.write_text(_marking(tmp_path), encoding="utf-8")
    py_compile.compile(str(source), str(folder / "mod.pyc"), doraise=True)
    return "demo.mod.v"


def _extension(_tmp_path: Path, folder: Path) -> str:
    """One of the standard library's, copied: loading it is running it."""
    suffixes = tuple(importlib.machinery.EXTENSION_SUFFIXES)
    where = [sysconfig.get_config_var("DESTSHARED"), str(Path(sys.base_prefix, "DLLs"))]
    for place in where:
        for one in sorted(Path(place).glob("_*")) if place else ():
            if one.name.endswith(suffixes):
                shutil.copy(one, folder / one.name)
                return f"demo.{one.name.partition('.')[0]}.v"
    return pytest.skip("no extension module of the standard library in a file")


def _renamed(tmp_path: Path, folder: Path) -> str:
    """A compiled file whose code does not say that it is a module's."""
    code = compile(_marking(tmp_path), str(tmp_path / "elsewhere.py"), "exec")
    data = importlib.util.MAGIC_NUMBER + bytes(12)
    data += marshal.dumps(code.replace(co_name="other"))
    (folder / "mod.pyc").write_bytes(data)
    return "demo.mod.v"


@pytest.mark.parametrize("module", [_source, _compiled, _renamed, _extension])
def test_a_module_no_rule_left_out_is_stopped(
    tmp_path: Path,
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    module: Callable[[Path, Path], str],
) -> None:
    attr = module(tmp_path, root / "demo")
    (root / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["setuptools"]\n'
        'build-backend = "setuptools.build_meta"\n'
        '[project]\nname = "demo"\ndynamic = ["version"]\n'
        '[tool.setuptools]\npackages = ["demo"]\n'
        f'[tool.setuptools.dynamic]\nversion = {{attr = "{attr}"}}\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(rules, "_confine_pyproject", lambda *_: None)
    with reading_remote_clone(str(root)):
        _merkle, files, cleanup = get_wheel_files(root)
    cleanup()
    assert not (tmp_path / "RAN").exists()
    assert not [name for name in sys.modules if name.startswith("demo")]
    # The heuristic's list, after the line that says why.
    assert "demo/__init__.py" in [f.distribution_path for f in files]
    said = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert f"Setuptools file discovery failed; {_REFUSED}" in said[0]
    assert sys.getprofile() is None


def test_a_version_function_no_rule_left_out_is_stopped(
    tmp_path: Path,
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _source(tmp_path, root / "demo")
    (root / "pyproject.toml").write_text(
        '[project]\nname = "demo"\ndynamic = ["version"]\n', encoding="utf-8"
    )
    table = {"source": "scm", "version_format": "demo.mod:v"}
    monkeypatch.setattr(pdm, "_version_source", lambda *_: "scm")
    monkeypatch.delenv("PDM_BUILD_SCM_VERSION", raising=False)
    data = {"tool": {"pdm": {"version": table}}}
    with reading_remote_clone(str(root)):
        found = pdm.resolve_pdm_dynamic_version(root, data, ["version"])
    assert found == (None, None)
    assert not (tmp_path / "RAN").exists()
    assert _REFUSED in caplog.text


def _bare() -> SimpleNamespace:
    """The frame of another caller of ``exec``."""
    return SimpleNamespace(f_code=None, f_locals={})


def _exec(code: object, names: object) -> tuple[str, Any, object]:
    """The profile event of the import system running *code* in *names*."""
    args = (code,) if names is None else (code, names)
    return "c_call", SimpleNamespace(f_code=None, f_locals={"args": args}), exec


def _create_dynamic(origin: str) -> tuple[str, Any, object]:
    """The profile event of an extension module loaded from *origin*."""
    args = (SimpleNamespace(origin=origin),)
    frame = SimpleNamespace(
        f_code=SimpleNamespace(co_name="_call_with_frames_removed"),
        f_locals={"args": args},
    )
    return "c_call", frame, _imp.create_dynamic


def _module(code: str, file: str | None) -> tuple[str, Any, object]:
    """The profile event of a module that starts, its code and the import
    system naming its file."""
    frame = SimpleNamespace(
        f_code=SimpleNamespace(co_name="<module>", co_filename=code, co_flags=0),
        f_globals={} if file is None else {"__file__": file},
    )
    return "call", frame, None


@pytest.mark.parametrize(
    ("event", "stops"),
    [
        (lambda clone, away: _module(clone, None), True),
        (lambda clone, away: _module(away, clone), True),
        (lambda clone, away: _module(away, away), False),
        (lambda clone, away: _module("<frozen x>", None), False),
        (lambda clone, away: _module("<x>", f"{away}\0"), True),
        (lambda clone, away: _exec(compile("", clone, "exec"), None), True),
        (lambda clone, away: _exec(compile("", away, "exec"), {}), False),
        (lambda clone, away: _exec("text", None), False),
        (
            lambda clone, away: _exec(compile("", away, "exec"), {"__file__": clone}),
            True,
        ),
        (
            lambda clone, away: (
                "c_call",
                SimpleNamespace(f_code=None, f_locals={}),
                exec,
            ),
            False,
        ),
        (lambda clone, away: _create_dynamic(clone), True),
        (lambda clone, away: _create_dynamic(away), False),
    ],
    ids="code file elsewhere frozen nul exec exec-elsewhere text exec-file no-args "
    "extension extension-elsewhere".split(),
)
def test_the_hook_stops_a_module_of_the_clone_only(
    tmp_path: Path,
    root: Path,
    event: Callable[[str, str], tuple[str, Any, object]],
    stops: bool,
) -> None:
    """The hook itself: a profile hook is not traced, so it is called here."""
    # pylint: disable=protected-access
    name, frame, arg = event(str(root / "demo" / "x.py"), str(tmp_path / "x.py"))
    with reading_remote_clone(str(root)):
        deadline = guard._Deadline(root / "demo", "")
        deadline._until = time.monotonic() + 60
        with pytest.raises(guard._CloneCode) if stops else nullcontext():
            deadline._check(frame, name, arg)


@pytest.mark.parametrize(
    ("args", "folder", "stops"),
    [
        (["git", "log"], "", False),
        (["git", "log"], "demo", True),
        (["git", "log"], "..", False),
        ("git log", "demo", True),
        (b"git", "demo", True),
        (["/usr/bin/GIT.exe"], "demo", True),
        (("git", "log"), "demo", True),
        (Path("git"), "demo", True),
        (["hg", "id"], "", True),
        (["hg", "id"], "demo", True),
        (["bzr"], "", True),
        (["brz"], "", True),
        (["jj"], "", True),
        (["svn"], "", True),
        (["python"], "demo", False),
        ([], "demo", False),
        ("", "demo", False),
        (7, "demo", False),
    ],
    ids=str,
)
def test_the_hook_stops_a_version_control_program_in_the_clone(
    root: Path, args: object, folder: str, stops: bool
) -> None:
    """All but Git at the root, whose settings Pitloom's own clone wrote."""
    # pylint: disable=protected-access
    with reading_remote_clone(str(root)):
        deadline = guard._Deadline(root / "demo", "")
        with pytest.raises(guard._CloneCode) if stops else nullcontext():
            deadline._refuse_program({"args": args, "cwd": str(root / folder)})


def test_a_path_that_does_not_resolve_is_the_clones(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # pylint: disable-next=protected-access
    deadline = guard._Deadline(root, "")

    def loop(*_: object) -> bool:
        raise OSError("a loop of links")

    monkeypatch.setattr(guard, "is_inside", loop)
    # pylint: disable-next=protected-access
    assert deadline._in_clone(str(root / "x"))


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs symlinks")
def test_a_module_reached_by_a_link_from_elsewhere_is_the_clones(
    tmp_path: Path, root: Path
) -> None:
    (tmp_path / "link").symlink_to(root, target_is_directory=True)
    # pylint: disable-next=protected-access
    deadline = guard._Deadline(root, "")
    # pylint: disable-next=protected-access
    assert deadline._in_clone(str(tmp_path / "link" / "x.py"))
