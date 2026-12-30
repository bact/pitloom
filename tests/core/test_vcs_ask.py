# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What Poetry and PDM ask Git of a local project starts no program that the
settings of the repository found there name, and has the same answers.

See also: :mod:`tests.core.models_wheel.test_models_wheel_clone_vcs` (a Git
URL's clone).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from pitloom.core import vcs_ask
from pitloom.core.models import get_wheel_files
from pitloom.core.vcs_ask import quiet_environ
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


@pytest.fixture(name="project")
def _project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A Poetry project at tag ``v3.1`` with an ignored file."""
    monkeypatch.delenv("PDM_BUILD_SCM_VERSION", raising=False)
    root = tmp_path / "project"
    _fill(root)
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "x")
    git(root, "tag", "v3.1")
    (root / "demo" / "ignored.txt").write_bytes(b"")
    return root


def _fill(root: Path) -> None:
    (root / "demo").mkdir(parents=True)
    (root / "demo" / "__init__.py").write_bytes(b"")
    (root / ".gitignore").write_bytes(b"ignored.txt\n")
    (root / "pyproject.toml").write_text(_POETRY, encoding="utf-8")


def _listed(project: Path) -> set[str]:
    _merkle, files, cleanup = get_wheel_files(project)
    cleanup()
    return {f.distribution_path for f in files}


def _version(project: Path) -> str | None:
    return resolve_pdm_dynamic_version(project, _SCM, ["version"])[0]


def _monitor(project: Path, mark: str) -> Path:
    git(project, "config", "core.fsmonitor", f"touch '{mark}'; false")
    return project


def _hook(project: Path, mark: str) -> Path:
    hook = project / ".git" / "hooks" / "post-index-change"
    hook.parent.mkdir(exist_ok=True)
    hook.write_bytes(f"#!/bin/sh\ntouch '{mark}'\n".encode())
    hook.chmod(0o755)
    os.utime(project / "pyproject.toml", (1, 1))  # so that the index is written
    return project


def _transport(project: Path, mark: str) -> Path:
    """A partial clone that lacks an object."""
    (project / "demo" / "__init__.py").write_bytes(b"\n")
    git(project, "commit", "-qam", "y")
    git(project, "tag", "-f", "v3.1")
    for key, value in {
        "core.repositoryformatversion": "1",
        "extensions.partialClone": "origin",
        "remote.origin.url": "ssh://host.invalid/x",
        "remote.origin.promisor": "true",
        "core.sshCommand": f"touch '{mark}'; false",
    }.items():
        git(project, "config", key, value)
    tree = git(project, "rev-parse", "HEAD^{tree}")
    missing = project / ".git" / "objects" / tree[:2] / tree[2:]
    missing.chmod(0o600)  # Git writes it read-only: Windows would keep it.
    missing.unlink()
    return project


def _look_alike(project: Path, mark: str) -> Path:
    """A folder of the repository with the files of a repository."""
    folder = project / "sub"
    _fill(folder)
    for name in ("objects", "refs"):
        (folder / name).mkdir()
    (folder / "HEAD").write_bytes(b"ref: refs/heads/main\n")
    (folder / "config").write_text(
        "[core]\n\trepositoryformatversion = 0\n\tbare = false\n\tworktree = .\n"
        f"\tfsmonitor = \"touch '{mark}'; false\"\n",
        encoding="utf-8",
    )
    return folder


@pytest.mark.parametrize("trap", [_monitor, _hook, _transport, _look_alike])
def test_no_program_of_the_repositorys_settings_runs(
    tmp_path: Path, project: Path, trap: Callable[[Path, str], Path]
) -> None:
    ran = tmp_path / "RAN"
    folder = trap(project, ran.as_posix())
    _listed(folder)
    _version(folder)
    assert not ran.exists()
    # Not empty: asked without the settings, it runs. The index may have been
    # written since, and is again for a file that looks changed.
    os.utime(folder / "pyproject.toml", (2, 2))
    subprocess.run(["git", "status"], cwd=folder, check=False, capture_output=True)
    assert ran.exists()


def test_the_answers_are_the_same(tmp_path: Path, project: Path) -> None:
    """In the repository, in a worktree of it and in a repository in it."""
    git(project, "worktree", "add", "-q", "--detach", str(tmp_path / "tree"))
    (tmp_path / "tree" / "demo" / "ignored.txt").write_bytes(b"")
    inner = project / "inner"
    shutil.copytree(tmp_path / "project", inner, ignore=lambda *_: {"inner"})
    for where in (project, tmp_path / "tree", inner):
        assert _listed(where) == {"demo/__init__.py"}
        assert _version(where) == "3.1"


def test_the_users_own_settings_are_kept(
    tmp_path: Path, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PDM takes them out itself, and Git must then not look for them."""
    (tmp_path / "mine").write_bytes(b"*.py\n")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "core.excludesFile")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", str(tmp_path / "mine"))
    (project / "demo" / "mine.py").write_bytes(b"")
    assert _listed(project) == {"demo/__init__.py"}
    assert _version(project) == "3.1"


def test_a_changed_file_is_still_seen(project: Path) -> None:
    (project / "demo" / "__init__.py").write_bytes(b"changed\n")
    assert str(_version(project)).startswith("3.1+d")


def test_without_a_repository_or_git_nothing_is_ignored(
    tmp_path: Path, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    everything = {"demo/__init__.py", "demo/ignored.txt"}
    outside = tmp_path / "outside"
    _fill(outside)
    (outside / "demo" / "ignored.txt").write_bytes(b"")
    assert _listed(outside) == everything
    for program in (str(tmp_path / "not-there"), None):
        monkeypatch.setattr(vcs_ask, "path_lookup", lambda _name, p=program: p)
        assert _listed(project) == everything


def test_an_ignored_project_ignores_nothing(project: Path) -> None:
    (project / ".gitignore").write_bytes(b"nested/\n")
    _fill(project / "nested")
    (project / "nested" / "demo" / "ignored.txt").write_bytes(b"")
    assert _listed(project / "nested") == {"demo/__init__.py", "demo/ignored.txt"}
    # pylint: disable=protected-access
    assert vcs_ask._repository(project / "nested") is None
    assert vcs_ask._repository(project) is not None


@pytest.mark.parametrize(
    ("given", "first"), [("", 0), ("2", 2), ("two", 0), ("\u0662", 0)]
)
def test_the_settings_come_after_those_given(given: str, first: int) -> None:
    env = quiet_environ(given)
    assert env["GIT_CONFIG_COUNT"] == str(first + 3)
    keys = [env[f"GIT_CONFIG_KEY_{first + at}"] for at in range(3)]
    assert keys == ["safe.bareRepository", "core.fsmonitor", "core.hooksPath"]
    # Either one stops the fetch of a missing object; an older Git knows one.
    assert (env["GIT_NO_LAZY_FETCH"], env["GIT_ALLOW_PROTOCOL"]) == ("1", "none")


def _define(where: Path, *scope: str) -> None:
    git(where, "config", *scope, "filter.f.clean", "touch RAN; cat")


def _local(project: Path) -> None:
    _define(project)


def _included(project: Path) -> None:
    (project / "more").write_bytes(b'[filter "f"]\n\tprocess = touch RAN\n')
    git(project, "config", "include.path", "../more")


def _of_a_worktree(project: Path) -> None:
    git(project, "config", "extensions.worktreeConfig", "true")
    _define(project, "--worktree")


def _of_an_extension(project: Path) -> None:
    """Git LFS starts it, in the filter of the user's settings."""
    git(project, "config", "lfs.extension.foo.clean", "touch RAN")


def _of_files_elsewhere(project: Path) -> None:
    """A submodule whose settings place its files, and a submodule of its own,
    in another folder."""
    _of_a_submodule(project)
    inner, away = project / "inner", project / "away"
    git(inner, "config", "--unset", "filter.f.clean")
    shutil.copytree(inner, away / "deep")
    _define(away / "deep")
    git(inner, "config", "core.worktree", str(away))
    git(away, "--git-dir", str(inner / ".git"), "add", "deep")


def _of_a_submodule(project: Path) -> None:
    """Git asks a submodule whether it changed, with the settings it holds."""
    inner = project / "inner"
    shutil.copytree(project, inner, ignore=lambda *_: {"inner"})
    _define(inner)
    git(project, "add", "inner")
    git(project, "commit", "-qm", "inner")
    git(project, "tag", "-f", "v3.1")


@pytest.mark.parametrize(
    "define",
    [
        _local,
        _included,
        _of_a_worktree,
        _of_a_submodule,
        _of_files_elsewhere,
        _of_an_extension,
    ],
)
def test_no_version_where_the_repository_defines_a_filter(
    project: Path, caplog: pytest.LogCaptureFixture, define: Callable[[Path], None]
) -> None:
    (project / ".gitattributes").write_bytes(b"* filter=f\n")
    git(project, "add", "-A")
    git(project, "commit", "-qm", "attributes")
    git(project, "tag", "-f", "v3.1")
    define(project)
    for changed in project.rglob("__init__.py"):
        os.utime(changed, (1, 1))
    assert _version(project) is None
    assert not list(project.rglob("RAN"))
    assert [getattr(r, "pitloom_code", None) for r in caplog.records] == [
        "dynamic-field-needs-build"
    ]
    assert "scm with a filter in the Git settings" in caplog.text
    caplog.clear()
    said: set[str] = set()
    answer = resolve_pdm_dynamic_version(
        project, _SCM, ["version"], quiet=True, said=said
    )
    assert answer == (None, None) and said == {"version"}
    assert not caplog.records


def test_a_filter_of_the_repository_runs_where_a_build_is_allowed(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (project / ".gitattributes").write_bytes(b"*.py filter=f\n")
    git(project, "add", "-A")
    git(project, "commit", "-qm", "attributes")
    git(project, "tag", "-f", "v3.1")
    _local(project)
    ran = project / "RAN"
    for allow, line in {
        None: "is not resolvable without running project code",
        False: "is not resolved without BuildOptions.allow, as",
    }.items():
        os.utime(project / "demo" / "__init__.py", (1, 1))
        answer = resolve_pdm_dynamic_version(
            project, _SCM, ["version"], allow_build=allow
        )
        assert answer == (None, None) and not ran.exists()
        assert line in caplog.records[-1].getMessage()
    caplog.clear()
    version, _source = resolve_pdm_dynamic_version(
        project, _SCM, ["version"], allow_build=True
    )
    assert str(version).startswith("3.1") and ran.exists()
    assert not caplog.records


def test_a_folder_that_looks_like_a_repository_to_an_old_git(
    tmp_path: Path, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One before 2.38 knows no ``safe.bareRepository``."""
    # pylint: disable-next=protected-access
    monkeypatch.setattr(vcs_ask, "_SETTINGS", vcs_ask._SETTINGS[1:])
    folder = _look_alike(project, (tmp_path / "RAN").as_posix())
    _define(folder, "--file", "config")
    assert _version(folder) is None
    assert not (tmp_path / "RAN").exists() and not (folder / "RAN").exists()


def test_a_filter_of_the_user_changes_nothing(
    tmp_path: Path, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As Git LFS is installed."""
    mine = tmp_path / "home" / ".gitconfig"
    mine.parent.mkdir()
    mine.write_bytes(b'[filter "lfs"]\n\tclean = cat\n\tprocess =\n')
    monkeypatch.setenv("HOME", str(mine.parent))
    monkeypatch.setenv("USERPROFILE", str(mine.parent))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    assert _version(project) == "3.1"


@pytest.mark.parametrize("skip", ["", " --skip"])
def test_git_lfs_installed_in_the_repository_changes_nothing(
    project: Path, skip: str
) -> None:
    """``git lfs install --local``, as a CI checkout does it."""
    git(project, "config", "filter.lfs.clean", "git-lfs clean -- %f")
    git(project, "config", "filter.lfs.process", f"git-lfs filter-process{skip}")
    assert _version(project) == "3.1"
    git(project, "config", "filter.lfs.clean", "touch RAN; git-lfs clean -- %f")
    assert _version(project) is None


def test_a_submodule_not_checked_out_is_passed_over(project: Path) -> None:
    _of_a_submodule(project)
    (project / "inner").rename(project.parent / "elsewhere")
    assert str(_version(project)).startswith("3.1")


def test_a_git_that_cannot_say_whose_a_filter_is_gives_no_version() -> None:
    """Before 2.26."""
    # pylint: disable-next=protected-access
    assert vcs_ask._set_filter(lambda _args, _folder: (129, ""), ".", set())


def test_a_submodule_that_leads_back_is_asked_once(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    asked: list[str] = []

    def ask(args: tuple[str, ...], folder: str) -> tuple[int, str]:
        asked.append(folder)
        answers = {"config": (1, ""), "rev-parse": (0, folder)}
        return answers.get(args[0], (0, "160000 0 0\t.\0"))

    # pylint: disable-next=protected-access
    assert not vcs_ask._set_filter(ask, str(tmp_path), set())
    assert len(asked) == 3


@pytest.fixture(name="ask_pdm")
def _ask_pdm() -> Iterator[Callable[..., tuple[int, str, str]]]:
    """The function pdm-backend starts a program with, replaced once, asked
    for Pitloom."""
    # pylint: disable-next=import-outside-toplevel
    from pdm.backend.hooks.version import scm

    with vcs_ask.ask_for_pdm():
        # pylint: disable-next=protected-access
        ask: Callable[..., tuple[int, str, str]] = scm._subprocess_call
    with vcs_ask.ask_for_pdm():
        # pylint: disable-next=protected-access
        assert scm._subprocess_call is ask
        yield ask


@pytest.mark.parametrize(
    ("said", "asked"),
    [
        *[("5.2.2", False), ("5.3", True), ("7.2.6", True), ("4.9", False)],
        *[("?", False), ("", False)],
    ],
)
def test_pdm_starts_a_mercurial_that_leaves_the_settings_unread(
    monkeypatch: pytest.MonkeyPatch,
    ask_pdm: Callable[..., tuple[int, str, str]],
    said: str,
    asked: bool,
) -> None:
    # pylint: disable-next=protected-access
    vcs_ask._skips_settings.cache_clear()
    program = os.path.abspath("hg")
    monkeypatch.setattr(vcs_ask, "path_lookup", lambda _name: program)
    given: list[tuple[list[str], dict[str, str]]] = []

    class Started:
        """A Mercurial of a version."""

        returncode = 0 if said else 255
        args: object = None

        def __init__(self, cmd: list[str], **options: object) -> None:
            assert isinstance(options["env"], dict)
            given.append((cmd, options["env"]))
            if cmd[1] == "version":
                assert options["cwd"] == Path(program).anchor

        def __enter__(self) -> object:
            return self

        def __exit__(self, *_: object) -> None:
            pass

        def poll(self) -> int:
            """Ended."""
            return self.returncode

        def communicate(self, *_: object, **__: object) -> tuple[bytes, bytes]:
            """Its output."""
            return f"Mercurial Distributed SCM (version {said})".encode(), b""

    monkeypatch.setattr(subprocess, "Popen", Started)
    answer = ask_pdm(["hg", "id"], ".", {"OWN": "1"})
    # pylint: disable-next=protected-access
    vcs_ask._skips_settings.cache_clear()
    assert (answer[0] == 0) is asked
    assert [cmd[1] for cmd, _ in given] == ["version", "id"][: 1 + asked]
    assert all(env["HGRCSKIPREPO"] == "1" for _, env in given)
    assert ("OWN" in given[-1][1]) is asked


def test_pdm_is_refused_what_starts_a_filter_only(
    project: Path, ask_pdm: Callable[..., tuple[int, str, str]]
) -> None:
    git(project, "config", "filter.f.clean", "cat")
    assert ask_pdm(["git", "rev-parse", "--show-toplevel"], project)[0] == 0
    with pytest.raises(vcs_ask.RepositoryFilterError):
        ask_pdm(["git", "status"], project)


def test_pdm_starts_no_program_out_of_path(
    monkeypatch: pytest.MonkeyPatch, ask_pdm: Callable[..., tuple[int, str, str]]
) -> None:
    """Windows would try the current directory first."""
    monkeypatch.setattr(vcs_ask, "path_lookup", lambda _name: None)
    assert ask_pdm("git status", ".") == (127, "", "")


def test_pdm_asked_by_another_program_is_as_before(project: Path) -> None:
    """One that builds in the process Pitloom was used in."""
    # pylint: disable-next=import-outside-toplevel
    from pdm.backend.hooks.version import scm

    assert _version(project) == "3.1"
    git(project, "config", "filter.f.clean", "cat")
    assert _version(project) is None
    found = scm.get_version_from_scm(project)
    assert found is not None and str(found.version) == "3.1"
