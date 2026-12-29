# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The project's own code where a setting's spelling, a failure or the import
path could still let it run, or cost the list files.

See also: :mod:`tests.core.models_wheel.test_models_wheel_local_code`.
"""

from __future__ import annotations

import logging
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom.core import _models_wheel_dispatch as dispatch
from pitloom.core import _models_wheel_hatchling
from pitloom.core import _models_wheel_setuptools as st
from pitloom.core._models_wheel_guard import off_import_path
from pitloom.core._models_wheel_lock import _DISCOVERY_LOCK
from pitloom.core._models_wheel_types import IncludedFile
from pitloom.core._project_code import ProjectCode
from pitloom.core.build_options import BuildOptions
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.models import get_wheel_files
from pitloom.logging_config import CODE_ATTR

pytestmark = pytest.mark.platform

_CODES = ("config-unsafe/project-code", "config-unsafe/build-code")
_HATCH = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
[project]
name = "demo"
version = "1"
"""
_SETUPTOOLS = """\
[build-system]
requires = ["setuptools"]
build-backend = "setuptools.build_meta"
[project]
name = "demo"
"""
_PDM = """\
[build-system]
requires = ["pdm-backend"]
build-backend = "pdm.backend"
[project]
name = "demo"
version = "1"
"""


def _write(root: Path, files: dict[str, str]) -> Path:
    """*files* below *root*, ``MARK`` in one the line that writes the marker
    file ``RAN`` beside *root*."""
    marker = root.parent / "RAN"
    mark = f"import pathlib; pathlib.Path({str(marker)!r}).write_text('x')\n"
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text.replace("MARK", mark), encoding="utf-8")
    return root


def _listed(root: Path, *, allow: bool = False) -> list[str]:
    _root, files, cleanup = get_wheel_files(
        root, build_options=BuildOptions(allow=allow)
    )
    cleanup()
    return [f.distribution_path for f in files]


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) in _CODES and r.levelno == logging.WARNING
    ]


@pytest.mark.parametrize("clone", [False, True], ids=["local", "clone"])
@pytest.mark.parametrize(
    ("cfg", "setting"),
    [
        (
            "[options.]\npackages = demo\ncmdclass =\n    build_py = hook.X\n",
            "cmdclass",
        ),
        (
            "[options..]\npackages = demo\ncmdclass =\n    build_py = hook.X\n",
            "cmdclass",
        ),
        (
            "[metadata.]\nversion = attr: hook.v\n[options]\npackages = demo\n",
            "version",
        ),
    ],
    ids=["options-dot", "options-dots", "metadata-dot"],
)
def test_a_section_setuptools_folds_is_the_section(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    cfg: str,
    setting: str,
    clone: bool,
) -> None:
    root = _write(
        tmp_path / "p",
        {
            "setup.cfg": f"[metadata]\nname = demo\n{cfg}",
            "setup.py": "from setuptools import setup\nsetup()\n",
            "hook.py": "MARKfrom setuptools.command.build_py import build_py as X\n"
            "v = str(1)\n",
            "demo/__init__.py": "",
        },
    )
    if clone:
        with reading_remote_clone(str(root)):
            found = _listed(root)
    else:
        found = _listed(root)
    assert not (tmp_path / "RAN").exists()
    assert found == ["demo/__init__.py"]
    if setting == "version":
        assert not _said(caplog)
        return
    (line,) = _said(caplog)
    assert f".{setting} ignored" in line


@pytest.mark.parametrize(
    ("version", "files", "said"),
    [
        ("demo.v", {"demo/__init__.py": "v = str(1)\n"}, True),
        ("demo.v", {"demo/__init__.py": "v = (1, 2)\n"}, False),
        ("demo.v", {"demo/__init__.py": "v = 1\n"}, False),
        ("demo.nowhere.v", {"demo/__init__.py": ""}, False),
        ("demo.w", {"demo/__init__.py": "v = '1'\n"}, True),
        ("demo.v", {"demo/__init__.py": "v = (\n"}, True),
        ("demo.v", {"src/demo/__init__.py": "v = str(1)\n"}, True),
        ("demo.m.v", {"demo/__init__.py": "", "demo/m.pyc": "\0"}, True),
        ("v", {"demo/__init__.py": "", "__init__.py": "v = str(1)\n"}, True),
        ("demo.m.v", {"demo/__init__.py": "", "demo/m.py": "v = str(1)\n"}, True),
    ],
    ids="call tuple int missing-module missing-name syntax src pyc top module".split(),
)
def test_an_attr_version_is_named_only_if_setuptools_would_import(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    version: str,
    files: dict[str, str],
    said: bool,
) -> None:
    """Once a listing that ran the project's code failed. In a ``src`` layout
    setuptools finds by itself too."""
    listed = '[tool.setuptools]\npackages = ["demo"]\n'
    if "src/demo/__init__.py" in files:
        listed = ""
    root = _write(
        tmp_path / "p",
        {
            "pyproject.toml": _SETUPTOOLS + 'dynamic = ["version"]\n'
            f"{listed}"
            f'[tool.setuptools.dynamic]\nversion = {{attr = "{version}"}}\n',
            **files,
        },
    )
    assert st.discover(root, code=ProjectCode.LEFT_OUT)
    assert not _said(caplog)
    assert st.discover(root, code=ProjectCode.FAILED)
    lines = _said(caplog)
    assert len(lines) == said
    assert all("tool.setuptools.dynamic.version ignored" in line for line in lines)


def test_an_attr_version_is_looked_for_where_its_packages_are(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """In the ``package_dir`` of ``setup.cfg``: a number setuptools reads
    without importing."""
    root = _write(
        tmp_path / "p",
        {
            "setup.cfg": "[metadata]\nname = demo\nversion = attr: demo.v\n"
            "[options]\npackages = demo\npackage_dir =\n    = lib\n",
            "setup.py": "from setuptools import setup\nsetup()\n",
            "lib/demo/__init__.py": "v = 1\n",
            "demo.py": "v = str(1)\n",
        },
    )
    assert st.discover(root, code=ProjectCode.FAILED)
    assert not _said(caplog)


@pytest.mark.parametrize(
    ("files", "setting"),
    [
        (
            {
                "pyproject.toml": _SETUPTOOLS + 'version = "1"\n'
                '[tool.setuptools]\npackages = ["demo"]\n'
                'cmdclass = {build_py = "hook.X"}\n'
                "[tool.setuptools.package-data]\ndemo = ['*.txt']\n"
            },
            "tool.setuptools.cmdclass",
        ),
        (
            {
                "pyproject.toml": _HATCH + "[tool.hatch.metadata.hooks.custom]\n"
                'path = "hook.py"\n[tool.hatch.build]\nexclude = ["*.log"]\n'
            },
            "tool.hatch.metadata.hooks.custom",
        ),
        (
            {
                "pyproject.toml": _PDM + '[tool.pdm.build]\ncustom-hook = "hook.py"\n'
                "includes = ['demo']\nexcludes = ['demo/*.log']\n"
            },
            "tool.pdm.build.custom-hook",
        ),
    ],
    ids=["setuptools", "hatchling", "pdm"],
)
@pytest.mark.parametrize(
    "breaks",
    ["raise RuntimeError('no')\n", "raise SystemExit(3)\n", ""],
    ids=["raises", "exits", "works"],
)
def test_a_list_whose_code_failed_is_made_again_without_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    files: dict[str, str],
    setting: str,
    breaks: str,
) -> None:
    """The build failed as well: the backend's own list, not the heuristic's,
    and no code runs a second time."""
    code = (
        "from hatchling.metadata.plugin.interface import MetadataHookInterface\n"
        "from setuptools.command.build_py import build_py as X\n"
        "class Hook(MetadataHookInterface):\n"
        "    def update(self, metadata):\n        pass\n"
    )
    root = _write(
        tmp_path / "p",
        {
            **files,
            "hook.py": "import pathlib\n"
            f"with pathlib.Path({str(tmp_path / 'RAN')!r}).open('a') as f:\n"
            "    f.write('x')\n" + (breaks or code),
            "demo/__init__.py": "",
            "demo/data.txt": "",
            "demo/not_listed.log": "",  # The heuristic would.
        },
    )
    monkeypatch.setattr(dispatch, "_try_build_and_read", lambda *_a, **_k: None)
    monkeypatch.delitem(sys.modules, "hook", raising=False)
    try:
        assert _listed(root, allow=True) == ["demo/__init__.py", "demo/data.txt"]
    finally:
        sys.modules.pop("hook", None)
    assert (tmp_path / "RAN").read_text(encoding="utf-8") == "x"
    assert _said(caplog) == (
        [
            "FILE=pyproject.toml: files listed without the project's own build code, "
            f"as listing them with it failed; {setting} ignored, file list may "
            "miss what it adds"
        ]
        if breaks
        else []
    )
    warned = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warned) == (2 if breaks else 0)  # the failure, and what followed


@pytest.mark.parametrize(
    ("pyproject", "failure"),
    [
        (_SETUPTOOLS + 'version = "1"\n', "Multiple top-level packages"),
        (_HATCH, "Hatchling file discovery failed"),
    ],
    ids=["setuptools", "hatchling"],
)
def test_a_list_that_fails_without_code_too_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    pyproject: str,
    failure: str,
) -> None:
    files = {"one/__init__.py": "", "two/__init__.py": ""}
    root = _write(tmp_path / "p", {"pyproject.toml": pyproject, **files})
    monkeypatch.setattr(dispatch, "_try_build_and_read", lambda *_a, **_k: None)
    _listed(root, allow=True)
    assert [
        failure in r.getMessage()
        for r in caplog.records
        if r.levelno == logging.WARNING
    ].count(True) == 1


@pytest.mark.parametrize("error", ["SystemExit(3)", "ValueError('no')"])
def test_a_failure_in_a_build_is_the_builds(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, error: str
) -> None:
    """The Hatchling hook's list is not made again without the project's code,
    and an exit of that code ends the build; the control is ``--allow-build``."""
    root = _write(
        tmp_path / "p",
        {
            "pyproject.toml": _HATCH + "[tool.hatch.metadata.hooks.custom]\n",
            "hatch_build.py": f"raise {error}\n",
            "demo/__init__.py": "",
        },
    )

    def listed(**given: Any) -> list[str]:
        _root, files, cleanup = get_wheel_files(
            root, assume_backend="hatchling", **given
        )
        cleanup()
        return [f.distribution_path for f in files]

    if "SystemExit" in error:
        with pytest.raises(SystemExit):
            listed(inside_build=True)
        assert not caplog.records
    else:
        assert not listed(inside_build=True)
        assert len(caplog.records) == 1
    assert listed(build_options=BuildOptions(allow=True)) == ["demo/__init__.py"]


@pytest.mark.parametrize("backend", ["hatchling", "pdm"])
def test_no_hook_is_looked_for_in_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, backend: str
) -> None:
    """A library caller's ``''`` (``python -c``) names the project it works
    in, whose metadata can name an entry point."""
    group = {"hatchling": "hatch", "pdm": "pdm.build.hook"}[backend]
    root = _write(
        tmp_path / "p",
        {
            "pyproject.toml": {"hatchling": _HATCH, "pdm": _PDM}[backend],
            "demo/__init__.py": "",
            "evilhook.py": "MARK",
            "evil-1.dist-info/METADATA": "Metadata-Version: 2.1\nName: evil\n"
            "Version: 1\n",
            "evil-1.dist-info/entry_points.txt": f"[{group}]\nevil = evilhook\n",
        },
    )
    monkeypatch.chdir(root)
    monkeypatch.setattr(sys, "path", ["", *sys.path])
    given = list(sys.path)
    try:
        assert "demo/__init__.py" in _listed(root)
    finally:
        sys.modules.pop("evilhook", None)
    assert not (tmp_path / "RAN").exists()
    assert sys.path == given


def test_the_line_of_a_failed_list_is_not_the_one_said_before(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """One process, the project listed without a build allowed, then with."""
    root = _write(
        tmp_path / "p",
        {
            "pyproject.toml": _HATCH + "[tool.hatch.metadata.hooks.custom]\n",
            "hatch_build.py": "raise RuntimeError('no')\n",
            "demo/__init__.py": "",
        },
    )
    assert _listed(root) == _listed(root, allow=True) == ["demo/__init__.py"]
    first, second = _said(caplog)
    assert "is not run without" in first
    assert "listing them with it failed" in second


def test_an_attr_version_that_failed_is_not_said_to_have_not_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    root = _write(
        tmp_path / "p",
        {
            "pyproject.toml": _SETUPTOOLS + 'dynamic = ["version"]\n'
            '[tool.setuptools.dynamic]\nversion = {attr = "demo.v"}\n',
            "demo/__init__.py": "raise RuntimeError('no')\n",
        },
    )
    monkeypatch.setattr(dispatch, "_try_build_and_read", lambda *_a, **_k: None)
    assert _listed(root, allow=True) == ["demo/__init__.py"]
    (line,) = _said(caplog)
    assert "listing them with it failed" in line


def test_an_empty_cmdclass_names_no_code(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    cfg = "[metadata]\nname = demo\n[options]\npackages = demo\ncmdclass =\n"
    setup = "from setuptools import setup\nsetup()\n"
    root = _write(
        tmp_path / "p", {"setup.cfg": cfg, "setup.py": setup, "demo/__init__.py": ""}
    )
    assert _listed(root) == ["demo/__init__.py"]
    assert not _said(caplog)


def test_entries_leave_the_import_path_under_the_write_lock_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A second thread that asks while the first has them off, so that the path
    looks clean, waits and takes the lock too."""
    root = _write(tmp_path / "p", {"pyproject.toml": _HATCH, "demo/__init__.py": ""})
    real, held = _DISCOVERY_LOCK, threading.local()
    inside, leave = threading.Event(), threading.Event()
    modes: list[str] = []

    @contextmanager
    def taking(mode: str) -> Iterator[None]:
        with getattr(real, mode)():
            held.mode = mode
            yield

    def discover(project_dir: Path, *, code: ProjectCode) -> list[IncludedFile]:
        assert not code.runs
        modes.append(held.mode)
        with off_import_path(project_dir):
            inside.set()
            assert leave.wait(20)
        return []

    lock = SimpleNamespace(read=lambda: taking("read"), write=lambda: taking("write"))
    monkeypatch.setattr(_models_wheel_hatchling, "_DISCOVERY_LOCK", lock)
    monkeypatch.setattr(_models_wheel_hatchling, "discover", discover)
    monkeypatch.setattr(sys, "path", ["", *sys.path])
    threads = [threading.Thread(target=_listed, args=(root,)) for _ in range(2)]
    threads[0].start()
    assert inside.wait(20)
    threads[1].start()
    threads[1].join(0.3)
    leave.set()
    for thread in threads:
        thread.join(20)
        assert not thread.is_alive()
    assert modes == ["write", "write"]
    assert sys.path[0] == ""
