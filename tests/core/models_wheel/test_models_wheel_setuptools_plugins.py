# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A setuptools plugin installed beside Pitloom is not asked about a project
whose code may not run; the files it would add, those Git tracks, are listed.

See also: :mod:`tests.core.test_vcs_ask` (how Git is asked).
"""

from __future__ import annotations

import importlib.metadata
import logging
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, NoReturn

import pytest

# First imported here: it adds to sys.path what a monkeypatch would undo.
# pylint: disable-next=unused-import
import setuptools  # noqa: F401

from pitloom.core import _models_wheel_setuptools_plugins as plugins
from pitloom.core import vcs_ask
from pitloom.core._models_wheel_setuptools import discover
from pitloom.core._models_wheel_setuptools_plugins import without_plugins
from pitloom.core._project_code import ProjectCode
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.vcs_ask import RepositoryUnansweredError, tracked_files
from pitloom.logging_config import CODE_ATTR
from tests._git_http_server import git

pytestmark = pytest.mark.platform

_PYPROJECT = """\
[build-system]
requires = ["setuptools"]
build-backend = "setuptools.build_meta"
[project]
name = "demo"
version = "1.0"
[tool.setuptools]
packages = ["demo"]
"""
_PLUGIN = """\
from pathlib import Path
def _ran():
    Path(__file__).with_name("RAN").write_bytes(b"")
def finalize(dist):
    _ran()
def find(dirname=""):
    _ran()
    return ["demo/d.txt"]
"""


@pytest.fixture(autouse=True)
def _no_installed_finder(monkeypatch: pytest.MonkeyPatch) -> None:
    """Leaves out a file finder installed beside Pitloom (``setuptools-scm``),
    which would list files too."""
    given = importlib.metadata.entry_points
    installed = set(given(group="setuptools.file_finders"))

    def others(**params: Any) -> importlib.metadata.EntryPoints:
        found: Any = given(**params)
        return importlib.metadata.EntryPoints(e for e in found if e not in installed)

    for module in (importlib.metadata, plugins):
        monkeypatch.setattr(module, "entry_points", others)


@pytest.fixture(name="ran")
def _ran(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Installs a plugin, named as those of setuptools are; the file it writes
    when it is asked."""
    site = tmp_path / "site"
    about = site / "setuptools_bzr-1.0.dist-info"
    about.mkdir(parents=True)
    (site / "setuptools_bzr.py").write_bytes(_PLUGIN.encode())
    (about / "METADATA").write_bytes(b"Name: setuptools-bzr\nVersion: 1.0\n")
    (about / "entry_points.txt").write_bytes(
        b"[setuptools.finalize_distribution_options]\nx = setuptools_bzr:finalize\n"
        b"[setuptools.file_finders]\nx = setuptools_bzr:find\n"
    )
    monkeypatch.syspath_prepend(str(site))
    monkeypatch.delitem(sys.modules, "setuptools_bzr", raising=False)
    return site / "RAN"


def _fill(root: Path) -> Path:
    folder = root / "demo"
    (folder / "deep").mkdir(parents=True)
    (folder / "__init__.py").write_bytes(b"")
    (folder / "d.txt").write_bytes(b"")
    (folder / "deep" / "x.txt").write_bytes(b"")
    (root / "pyproject.toml").write_bytes(_PYPROJECT.encode())
    return root


def _commit(root: Path) -> Path:
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "x")
    return root


def _listed(project: Path, code: ProjectCode = ProjectCode.LEFT_OUT) -> list[str]:
    files = discover(project, code=code)
    assert files is not None
    return sorted(f.distribution_path.removeprefix("demo/") for f in files)


_ALL = ["__init__.py", "d.txt", "deep/x.txt"]


def test_the_plugin_is_asked_only_where_code_may_run(tmp_path: Path, ran: Path) -> None:
    project = _commit(_fill(tmp_path / "project"))
    (project / "demo" / "untracked.txt").write_bytes(b"")
    assert _listed(project) == _ALL
    assert not ran.exists()
    assert _listed(project, ProjectCode.RUN) == ["__init__.py", "d.txt"]
    assert ran.exists()


@pytest.mark.parametrize(
    "entry",
    [
        pytest.param("[distutils.commands]\negg_info = {}:Info", id="egg_info"),
        pytest.param("[distutils.commands]\nbuild_py = {}:Build", id="build_py"),
        pytest.param("[egg_info.writers]\nx.txt = {}:keyword", id="writer"),
        pytest.param(
            "[setuptools.finalize_distribution_options]\nx = {}:keyword", id="finalize"
        ),
    ],
)
@pytest.mark.parametrize("clone", [False, True], ids=["local", "clone"])
def test_no_kind_of_plugin_is_loaded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, entry: str, clone: bool
) -> None:
    """Each kind that listing the files of a project makes setuptools look for:
    the control is the discovery that may run code."""
    name = "setuptools_y"
    site = tmp_path / "site"
    about = site / f"{name}-1.0.dist-info"
    about.mkdir(parents=True)
    (site / f"{name}.py").write_bytes(
        b"from pathlib import Path\n"
        b"from setuptools.command.build_py import build_py as Build\n"
        b"from setuptools.command.egg_info import egg_info as Info\n"
        b"Path(__file__).with_name('RAN').write_bytes(b'')\n"
        b"def keyword(*_args): pass\n"
    )
    (about / "METADATA").write_bytes(b"Name: setuptools-y\nVersion: 1.0\n")
    (about / "entry_points.txt").write_bytes(entry.format(name).encode() + b"\n")
    monkeypatch.syspath_prepend(str(site))
    project = _fill(tmp_path / "project")
    (project / "pyproject.toml").unlink()
    (project / "setup.cfg").write_bytes(
        b"[metadata]\nname = demo\n[options]\npackages = demo\n"
        b"include_package_data = true\n"
    )

    monkeypatch.delitem(sys.modules, name, raising=False)
    if clone:
        with reading_remote_clone(str(project)):
            assert _listed(project) == ["__init__.py"]
    else:
        assert _listed(project) == ["__init__.py"]
    assert not (site / "RAN").exists()
    assert _listed(project, ProjectCode.RUN) == ["__init__.py"]
    assert (site / "RAN").exists()


@pytest.mark.parametrize("section", ["global", "options"])
@pytest.mark.parametrize("clone", [False, True], ids=["local", "clone"])
def test_a_package_of_commands_is_not_imported(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    section: str,
    clone: bool,
) -> None:
    """``command_packages`` names where a command that setuptools has no entry
    point for is imported from; either section sets it."""
    package = tmp_path / "site" / "commands_y"
    package.mkdir(parents=True)
    (package / "__init__.py").write_bytes(
        b"from pathlib import Path\nPath(__file__).with_name('RAN').write_bytes(b'')\n"
    )
    monkeypatch.syspath_prepend(str(package.parent))
    monkeypatch.delitem(sys.modules, "commands_y", raising=False)
    project = _fill(tmp_path / "project")
    (project / "pyproject.toml").unlink()
    setting = "command_packages = commands_y, distutils.command\n"
    (project / "setup.cfg").write_text(
        "[metadata]\nname = demo\n[options]\npackages = demo\n"
        "include_package_data = true\nscripts = setup.cfg\n"
        + (setting if section == "options" else f"[global]\n{setting}"),
        encoding="utf-8",
    )
    if clone:
        with reading_remote_clone(str(project)):
            assert _listed(project) == ["__init__.py"]
    else:
        assert _listed(project) == ["__init__.py"]
    assert not (package / "RAN").exists()
    named = "global" if clone and section == "global" else f"{section}.command_packages"
    assert f"; {named} ignored" in caplog.text
    _listed(project, ProjectCode.RUN)
    assert (package / "RAN").exists()


@pytest.mark.parametrize(
    ("entry", "said"),
    [
        ("[setuptools.file_finders]\nx = other_y:find", True),
        ("[distutils.commands]\nbuild_py = other_y:Build", True),
        ("[distutils.commands]\ntranslate = other_y:Translate", False),
        ("[setuptools.file_finders]\nx = setuptools_git:find", False),
    ],
    ids=["finder", "command", "own-command", "tracker"],
)
def test_a_plugin_that_may_change_the_list_is_said(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    entry: str,
    said: bool,
) -> None:
    """The tracked files are added only for a plugin known to add them."""
    about = tmp_path / "site" / "other_y-1.0.dist-info"
    about.mkdir(parents=True)
    (about / "METADATA").write_bytes(b"Name: other-y\nVersion: 1.0\n")
    (about / "entry_points.txt").write_bytes(entry.encode() + b"\n")
    monkeypatch.syspath_prepend(str(about.parent))
    project = _commit(_fill(tmp_path / "project"))
    assert _listed(project) == (_ALL if "setuptools_git" in entry else ["__init__.py"])
    lines = [r for r in caplog.records if "setuptools plugin" in r.getMessage()]
    assert [getattr(r, CODE_ATTR) for r in lines] == (
        ["file-discovery-needs-build"] if said else []
    )


def test_plugins_are_kept_from_the_thread_of_the_block_alone() -> None:
    """Another thread, and what comes after, finds every entry point."""
    group = "distutils.commands"
    given = importlib.metadata.entry_points
    every = list(given(group="console_scripts"))
    with ThreadPoolExecutor(1) as pool, without_plugins(ProjectCode.LEFT_OUT):
        inside = importlib.metadata.entry_points
        assert all(e.value.startswith("setuptools") for e in inside(group=group))
        assert len(inside(group="console_scripts")) < len(every)
        beside = pool.submit(lambda: list(inside(group="console_scripts"))).result()
    assert beside == every
    # Kept by a module first imported in the block, it hides nothing after.
    assert list(inside(group="console_scripts")) == every
    assert importlib.metadata.entry_points is given


def test_the_plugins_known_and_the_commands_that_list() -> None:
    """The finders of files under version control on PyPI, and each command
    whose ``get_source_files()`` or ``get_outputs()`` a wheel's files come from."""
    # pylint: disable=protected-access
    finders = "bzr git git_ls_files hg scm scm_git_archive svn".split()
    trackers = {"pbr", "vcs_versioning", *(f"setuptools_{one}" for one in finders)}
    assert trackers == plugins._TRACKERS
    commands = "build build_clib build_ext build_py build_scripts egg_info"
    assert set(commands.split()) == plugins._LISTING_COMMANDS


@pytest.mark.parametrize("name", [".git", ".hg", ".jj", ".svn", ".bzr"])
def test_a_folder_above_may_be_the_controlled_one(tmp_path: Path, name: str) -> None:
    (tmp_path / "top" / name).mkdir(parents=True)
    # pylint: disable-next=protected-access
    assert plugins._is_controlled(tmp_path / "top" / "project")


def test_without_a_plugin_git_is_not_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _commit(_fill(tmp_path / "project"))
    monkeypatch.setattr(vcs_ask, "path_lookup", pytest.fail)
    assert _listed(project) == ["__init__.py"]


@pytest.mark.usefixtures("ran")
def test_a_project_in_a_subfolder(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Of a local repository, and of a Git URL's clone."""
    top = tmp_path / "top"
    project = _fill(top / "py")
    (top / "other.txt").write_bytes(b"")
    _commit(top)
    assert _listed(project) == _ALL
    names = ["pyproject.toml", *(os.path.join("demo", *n.split("/")) for n in _ALL)]
    assert sorted(tracked_files(project) or ()) == sorted(names)
    with reading_remote_clone(str(top)):
        assert _listed(project) == _ALL
        assert sorted(tracked_files(project) or ()) == sorted(names)
    assert not caplog.records


@pytest.mark.usefixtures("ran")
@pytest.mark.parametrize(
    ("attribute", "left"),
    [
        ("demo/d.txt", ["__init__.py", "deep/x.txt"]),
        ("demo/deep", ["__init__.py", "d.txt"]),
        ("demo/deep/", ["__init__.py", "d.txt"]),
        ("demo", ["__init__.py"]),
    ],
)
def test_what_an_archive_leaves_out_is_not_added(
    tmp_path: Path, attribute: str, left: list[str]
) -> None:
    project = _fill(tmp_path / "project")
    (project / ".gitattributes").write_bytes(f"{attribute} export-ignore\n".encode())
    assert _listed(_commit(project)) == left


@pytest.mark.usefixtures("ran")
def test_the_files_of_a_submodule_are_added_where_checked_out(tmp_path: Path) -> None:
    project = _fill(tmp_path / "project")
    inner = project / "demo" / "inner"
    inner.mkdir()
    (inner / "y.txt").write_bytes(b"")
    _commit(inner)
    _commit(project)
    assert _listed(project) == [*_ALL, "inner/y.txt"]
    attributes = project / ".gitattributes"
    attributes.write_bytes(b"demo/inner/ export-ignore\n")
    assert _listed(project) == _ALL
    attributes.unlink()
    shutil.move(inner / ".git", tmp_path / "gone")
    assert _listed(project) == _ALL


def test_a_repository_is_read_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A submodule can be a link to what holds it."""
    (tmp_path / ".git").mkdir()
    said = {"ls-files": b"160000 0 0\t.\x00100644 0 0\ta\x00", "check-attr": b""}
    monkeypatch.setattr(vcs_ask, "_git", lambda _git, *a, **_: said[a[0]])
    # pylint: disable-next=protected-access
    assert vcs_ask._tracked("git", tmp_path, set()) == ["a"]


def _no_commit(project: Path) -> None:
    git(project, "init", "-q")
    git(project, "add", "-A")


def _another_tool(project: Path) -> None:
    (project / ".hg").mkdir()


def _archive(project: Path) -> None:
    (project / ".git_archival.txt").write_bytes(b"node: 0\n")


def _hg_archive(project: Path) -> None:
    (project / ".hg_archival.txt").write_bytes(b"node: 0\n")


@pytest.mark.usefixtures("ran")
@pytest.mark.parametrize(
    ("make", "said"),
    [
        *[(_no_commit, 1), (_another_tool, 1), (_archive, 1), (_hg_archive, 1)],
        (lambda _project: None, 0),
    ],
)
def test_a_list_without_the_tracked_files_is_said(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    make: Callable[[Path], None],
    said: int,
) -> None:
    project = _fill(tmp_path / "project")
    make(project)
    with caplog.at_level(logging.WARNING):
        assert _listed(project) == ["__init__.py"]
    assert [getattr(r, "pitloom_code", None) for r in caplog.records] == [
        "file-discovery-needs-build"
    ] * said


def test_no_git_is_no_answer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _commit(_fill(tmp_path / "project"))
    assert tracked_files(tmp_path / "project") is not None
    for program in (str(tmp_path / "not-there"), None):
        monkeypatch.setattr(vcs_ask, "path_lookup", lambda _name, p=program: p)
        assert tracked_files(tmp_path / "project") is None


@pytest.mark.usefixtures("ran")
def test_no_list_where_git_does_not_answer_for_the_tracked_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Not a list without them, and no line that names another remedy."""
    project = _commit(_fill(tmp_path / "project"))

    def times_out(command: list[str], **_: object) -> NoReturn:
        raise subprocess.TimeoutExpired(command, 120)

    monkeypatch.setattr(vcs_ask, "run_timed", times_out)
    with caplog.at_level(logging.WARNING), pytest.raises(RepositoryUnansweredError):
        discover(project, code=ProjectCode.LEFT_OUT)
    assert [getattr(r, "pitloom_code", None) for r in caplog.records] == ["over-cap"]
