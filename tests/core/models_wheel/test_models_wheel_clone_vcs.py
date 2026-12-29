# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A backend that asks Git in a Git URL's clone takes no setting of a folder
that looks like a repository of its own; what it lists stays the same.

See also: :mod:`tests.core.models_wheel.test_models_wheel_clone_refused` (a
module of the clone), :mod:`tests.core.test_vcs_ask` (a local project).
"""

from __future__ import annotations

import subprocess
import time
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from pitloom.core import _models_wheel_guard as guard
from pitloom.core._models_wheel_guard import discovery_deadline
from pitloom.core._models_wheel_types import CloneCodeRefusedError
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.models import get_wheel_files
from pitloom.extract.project.pdm import resolve_pdm_dynamic_version
from tests._git_http_server import git

pytestmark = pytest.mark.platform

_POETRY = """\
[build-system]
requires = ["poetry-core"]
build-backend = "poetry.core.masonry.api"
[project]
name = "demo"
version = "1.0"
description = "d"
"""
_SCM = {"tool": {"pdm": {"version": {"source": "scm"}}}}


@pytest.fixture(name="clone")
def _clone(tmp_path: Path) -> Path:
    """A clone at tag ``v3.1`` whose folder ``sub`` is a Poetry project, with
    the files of a repository whose settings name a program."""
    root = tmp_path / "clone"
    mark = (tmp_path / "RAN").as_posix()
    files = {
        "sub/pyproject.toml": _POETRY,
        "sub/demo/__init__.py": "",
        "sub/demo/ignored.txt": "tracked all the same\n",
        "sub/.gitignore": "ignored.txt\n",
        "sub/HEAD": "ref: refs/heads/main\n",
        "sub/objects/k": "",
        "sub/refs/k": "",
        "sub/config": "[core]\n\trepositoryformatversion = 0\n\tbare = false\n"
        f"\tworktree = .\n\tfsmonitor = \"touch '{mark}'; false\"\n",
    }
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-Af")
    git(root, "commit", "-qm", "x")
    git(root, "tag", "v3.1")
    return root


def test_the_folder_does_name_a_program(tmp_path: Path, clone: Path) -> None:
    """Git asked there runs it: the tests below are not empty."""
    subprocess.run(["git", "status"], cwd=clone / "sub", check=False)
    assert (tmp_path / "RAN").exists()


def test_poetry_lists_a_clones_files_without_git(
    tmp_path: Path, clone: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with reading_remote_clone(str(clone)):
        _merkle, files, cleanup = get_wheel_files(clone / "sub")
    cleanup()
    assert not (tmp_path / "RAN").exists()
    assert {f.distribution_path for f in files} >= {
        "demo/__init__.py",
        "demo/ignored.txt",
    }
    assert not caplog.records


def test_an_scm_version_is_asked_at_the_root_of_the_clone(
    tmp_path: Path, clone: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("PDM_BUILD_SCM_VERSION", raising=False)
    (clone / "sub" / "pyproject.toml").write_text(
        '[project]\nname = "demo"\ndynamic = ["version"]\n', encoding="utf-8"
    )
    git(clone, "commit", "-qam", "y")
    git(clone, "tag", "-f", "v3.1")
    with reading_remote_clone(str(clone)):
        version, _said = resolve_pdm_dynamic_version(clone / "sub", _SCM, ["version"])
    assert version == "3.1"
    assert not (tmp_path / "RAN").exists()


@pytest.mark.parametrize(
    ("args", "cwd", "stops"),
    [
        (["git", "status"], "clone", False),
        (["git", "status"], "clone/sub", True),
        (("/usr/bin/Git.EXE", "status"), "clone/sub", True),
        ("git status", "clone/sub", True),
        ([b"git"], b"clone/sub", True),
        (["git", "status"], "away", False),
        (["hg", "id"], "clone", True),
        (["hg", "id"], None, True),
        (["hg", "id"], "away", False),
        (["jj", "log"], "clone", True),
        (["svn", "info"], "clone", True),
        (["bzr", "tags"], "clone", True),
        (["brz", "tags"], "clone", True),
        (["where", "git"], "clone/sub", False),
        ([], "clone/sub", False),
        ("", "clone/sub", False),
    ],
    ids=[
        "git-root",
        "git-folder",
        "path-and-suffix",
        "string",
        "bytes",
        "git-elsewhere",
        "hg-root",
        "hg-here",
        "hg-elsewhere",
        "jj",
        "svn",
        "bzr",
        "brz",
        "other",
        "empty-list",
        "empty",
    ],
)
def test_the_hook_stops_a_program_that_takes_settings_from_the_clone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, args: Any, cwd: Any, stops: bool
) -> None:
    """The hook itself: a profile hook is not traced, so it is called here."""
    # pylint: disable=protected-access
    (tmp_path / "clone" / "sub").mkdir(parents=True)
    (tmp_path / "away").mkdir()
    monkeypatch.chdir(tmp_path / "clone")
    if cwd is not None:
        given = tmp_path / (cwd.decode() if isinstance(cwd, bytes) else cwd)
        cwd = str(given).encode() if isinstance(cwd, bytes) else given
    frame: Any = SimpleNamespace(
        f_code=guard._POPEN_CODE, f_locals={"args": args, "cwd": cwd}
    )
    with reading_remote_clone(str(tmp_path / "clone")):
        deadline = guard._Deadline(tmp_path / "clone" / "sub", "")
        deadline._until = time.monotonic() + 60
        with pytest.raises(guard._CloneCode) if stops else nullcontext():
            deadline._check(frame, "call", None)


def test_a_program_a_plugin_starts_in_the_clone_is_stopped(
    tmp_path: Path, clone: Path
) -> None:
    said = "git is not started in the downloaded repository"
    with reading_remote_clone(str(clone)):
        with pytest.raises(CloneCodeRefusedError, match=said):
            with discovery_deadline(clone / "sub"):
                subprocess.run(["git", "status"], cwd=clone / "sub", check=False)
    assert not (tmp_path / "RAN").exists()
