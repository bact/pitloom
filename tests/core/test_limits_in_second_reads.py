# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A run reads a project more than once, and one of its reads may be quiet. A
limit reached in any one of them is said in one line, exactly where the SBOM
lacks what it would have: whatever the surface.

See also: ``test_discovery_limit.py`` (the limit of a run).
"""

from __future__ import annotations

import importlib
import itertools
import re
import subprocess
import sys
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any, Final, NamedTuple
from unittest.mock import Mock

import pytest

from pitloom.__main__ import main
from pitloom.assemble import generate_project_sbom
from pitloom.core import _discovery_run, vcs_ask
from pitloom.core.own_process import ProcessEndedError, TooLongError
from pitloom.core.setup_cfg_length import SPACE_CHARACTERS, VALUE_CHARACTERS
from pitloom.core.timed_run import run_timed
from pitloom.embed import EmbedFileCache, embed_wheel_sbom
from pitloom.extract.project import _pdm_version_process, read_project
from tests._git_http_server import git

pytestmark = pytest.mark.platform

#: The default surface's second, quiet read.
_SETTINGS: Final = "[tool.pitloom]\nuse-lockfile = true\n"


class _Limit(NamedTuple):
    """A step with a limit: the module that starts its process, and a project
    that takes the step."""

    module: str
    toml: str


#: What ends, or is in, the line of a step that was lost.
_LOSS: Final = "it ended$|-second file-discovery cap; "
_HATCH: Final = '[build-system]\nrequires = []\nbuild-backend = "hatchling.build"\n'
_PDM: Final = '[build-system]\nrequires = []\nbuild-backend = "pdm.backend"\n'
_PROJECT: Final = '[project]\nname = "demo"\nauthors = [{name = "A"}]\n'
_FILE: Final = 'path = "demo/__init__.py"\n'
_LIMITS: Final = {
    "file-list": _Limit(
        "pitloom.core._discovery_run", f'{_HATCH}{_PROJECT}version="1"\n'
    ),
    "license-files": _Limit(
        "pitloom.extract.project._license_files_check",
        f'{_HATCH}{_PROJECT}version = "1"\nlicense-files = ["**/TERMS"]\n',
    ),
    "pdm-version": _Limit(
        "pitloom.extract.project._pdm_version_process",
        f'{_PDM}{_PROJECT}dynamic = ["version"]\nlicense-files = ["**/TERMS"]\n'
        f'[tool.pdm.version]\nsource = "file"\n{_FILE}',
    ),
    "hatch-pattern": _Limit(
        "pitloom.extract.project._hatch_version",
        f'{_HATCH}{_PROJECT}dynamic = ["version"]\n[tool.hatch.version]\n{_FILE}'
        "pattern = 'V = .(?P<version>[0-9])'\n",
    ),
}


def _project(root: Path, toml: str) -> Path:
    (root / "demo").mkdir(parents=True)
    (root / "demo/__init__.py").write_bytes(b'V = "1"\n__version__ = "1"\n')
    (root / "legal").mkdir()
    (root / "legal/TERMS").write_bytes(b"SPDX-License-Identifier: MIT\n")
    (root / "pyproject.toml").write_bytes((toml + _SETTINGS).encode())
    return root


def _wheel(path: Path) -> Path:
    info = "demo-1.dist-info"
    members = {
        "demo/__init__.py": b"",
        f"{info}/METADATA": b"Metadata-Version: 2.1\nName: demo\nVersion: 1\n",
        f"{info}/WHEEL": b"Wheel-Version: 1.0\nTag: py3-none-any\n",
        f"{info}/RECORD": b"",
    }
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in members.items():
            # Not by name: that takes the date of SOURCE_DATE_EPOCH, here before 1980.
            zf.writestr(zipfile.ZipInfo(name), data)
    return path


def _command(monkeypatch: pytest.MonkeyPatch, *args: object) -> None:
    monkeypatch.setattr(sys, "argv", ["loom", *map(str, args)])
    assert main() == 0


def _wheels(out: Path) -> list[Path]:
    return [_wheel(out / f"demo-1-{tag}-none-any.whl") for tag in ("py2", "py3")]


def _project_command(root: Path, out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    command = ["project", root, "-o", out / "o.json", "--offline"]
    # With a build allowed, these two let their own plugins ask Git.
    toml = (root / "pyproject.toml").read_text(encoding="utf-8")
    if '"scm"' not in toml and "setuptools" not in toml:
        command.append("--allow-build")
    _command(monkeypatch, *command)


def _project_library(root: Path, out: Path, _patch: pytest.MonkeyPatch) -> None:
    generate_project_sbom(root, output_path=out / "o.json", offline=True)


def _embed_command(root: Path, out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _command(
        monkeypatch, "embed-wheel", *_wheels(out), "--project-dir", root, "--offline"
    )


def _embed_library(root: Path, out: Path, _patch: pytest.MonkeyPatch) -> None:
    embed_wheel_sbom(_wheels(out)[0], project_dir=root)


def _embed_batch(root: Path, out: Path, _patch: pytest.MonkeyPatch) -> None:
    with EmbedFileCache() as cache:
        for wheel in _wheels(out):
            embed_wheel_sbom(wheel, project_dir=root, file_cache=cache)


def _sboms(out: Path) -> list[bytes]:
    """Every SBOM the surface wrote, the embedded ones in the wheels' order."""
    found = [path.read_bytes() for path in out.glob("o.json")]
    for wheel in sorted(out.glob("*.whl")):
        with zipfile.ZipFile(wheel) as zf:
            found += [zf.read(name) for name in zf.namelist() if "/sboms/" in name]
    return found


_SURFACES: Final = [
    _project_command,
    _project_library,
    _embed_command,
    _embed_library,
    _embed_batch,
]


class _Step:
    """A step that answers in this process, but for its call number *lost*, which
    ends in *error*."""

    def __init__(self, lost: int, error: Exception) -> None:
        self.calls = 0
        self._lost, self._error = lost, error

    def call(
        self, function: str, argument: object, *_args: object, **_options: object
    ) -> Any:
        self.calls += 1
        if self.calls == self._lost:
            raise self._error
        module, _, name = function.partition(":")
        return getattr(importlib.import_module(module), name)(argument)

    def run(self, command: list[str], **options: Any) -> Any:
        """In the place of :func:`pitloom.core.timed_run.run_timed`."""
        self.calls += 1
        if self.calls == self._lost:
            raise self._error
        return run_timed(command, **options)


@pytest.mark.parametrize(
    "surface",
    _SURFACES,
)
@pytest.mark.parametrize("limit", list(_LIMITS))
@pytest.mark.parametrize(
    "error",
    [TooLongError(stopped=True), ProcessEndedError("it ended")],
    ids=["over", "ended"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_loss_in_any_read_is_said_once_where_the_sbom_has_it(
    surface: Callable[[Path, Path, pytest.MonkeyPatch], None],
    limit: str,
    error: Exception,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The surface is run with the step lost at no call, at its first, at its
    second, ... until it makes no such call. No SBOM has a fact of a match of
    ``license-files``, which is said all the same."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1")
    module, toml = _LIMITS[limit]
    monkeypatch.setattr(
        _discovery_run, "needs_process", lambda _code: limit == "file-list"
    )
    whole: list[bytes] = []
    for lost in itertools.count():
        step = _Step(lost, error)
        monkeypatch.setattr(f"{module}.call_in_own_process", step.call)
        out = tmp_path / str(lost)
        out.mkdir()
        caplog.clear()
        surface(_project(out / "p", toml), out, monkeypatch)
        lines = [record.getMessage() for record in caplog.records]
        said = [line for line in lines if re.search(_LOSS, line)]
        found = _sboms(out)
        whole = whole or found
        assert len(said) == int(1 <= lost <= step.calls)
        assert (found != whole) == (bool(said) and limit != "license-files")
        if lost > step.calls:
            break


_HALF: Final = "a" * (VALUE_CHARACTERS // 2 + 1)


@pytest.mark.parametrize("surface", _SURFACES)
@pytest.mark.parametrize(
    ("values", "dynamic", "losses"),
    [
        (
            f"url = %(two)s\ntwo = %(half)s%(half)s\nhalf = {_HALF}\n",
            False,
            ["[metadata] url held as not stated", "file list not read"],
        ),
        (
            f"a{' ' * (SPACE_CHARACTERS + 1)}b = 1\n",
            True,
            ["file list not read", "no fact read from it"],
        ),
    ],
    ids=["interpolation", "white-space"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_each_loss_of_a_setup_cfg_over_a_cap_is_said_once(
    surface: Callable[[Path, Path, pytest.MonkeyPatch], None],
    values: str,
    dynamic: bool,
    losses: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The file is the same for every read, in this run and in the next."""
    toml = '[build-system]\nrequires = []\nbuild-backend = "setuptools.build_meta"\n'
    if dynamic:
        toml += f'{_PROJECT}dynamic = ["version"]\n'
        toml += '[tool.setuptools.dynamic]\nversion = {attr = "demo.V"}\n'
    root = _project(tmp_path / "p", toml)
    head = "[metadata]\nname = demo\nversion = 1\nauthor = A\n"
    (root / "setup.cfg").write_bytes(f"{head}{values}".encode())
    for run in ("first", "next"):
        (tmp_path / run).mkdir()
        caplog.clear()
        surface(root, tmp_path / run, monkeypatch)
        lines = [record.getMessage() for record in caplog.records]
        said = [
            line.rpartition("; ")[2] for line in lines if "-character setup" in line
        ]
        assert sorted(said) == losses


def _install_tracker(site: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A plugin of setuptools for the files that Git tracks, which Pitloom asks
    of Git in its place."""
    about = site / "setuptools_scm-1.dist-info"
    about.mkdir(parents=True)
    (about / "METADATA").write_bytes(b"Name: setuptools-scm\nVersion: 1\n")
    (about / "entry_points.txt").write_bytes(
        b"[setuptools.file_finders]\nx = setuptools_scm:find\n"
    )
    monkeypatch.syspath_prepend(str(site))


def _stop_the_clock_of_git(monkeypatch: pytest.MonkeyPatch) -> None:
    """The SBOM has the commit."""
    monkeypatch.delenv("PDM_BUILD_SCM_VERSION", raising=False)
    for name in ("GIT_AUTHOR_DATE", "GIT_COMMITTER_DATE"):
        monkeypatch.setenv(name, "2026-01-01T00:00:00Z")


def _repository(root: Path, toml: str) -> Path:
    _project(root, toml)
    for command in ("init -q", "add -A", "commit -q -m x", "tag 1"):
        git(root, *_AUTHOR, *command.split())
    return root


_AUTHOR: Final = ("-c", "user.name=a", "-c", "user.email=a@b.example")
_GIT: Final = {
    "pdm-version": f'{_PDM}{_PROJECT}dynamic = ["version"]\n'
    '[tool.pdm.version]\nsource = "scm"\n',
    "pdm-version-own-process": f'{_PDM}{_PROJECT}dynamic = ["version"]\n'
    'license-files = ["**/TERMS"]\n[tool.pdm.version]\nsource = "scm"\n',
    "poetry-ignored": "[build-system]\nrequires = []\n"
    f'build-backend = "poetry.core.masonry.api"\n{_PROJECT}version = "1"\n',
    "setuptools-tracked": "[build-system]\nrequires = []\n"
    f'build-backend = "setuptools.build_meta"\n{_PROJECT}version = "1"\n'
    '[tool.setuptools]\npackages = ["demo"]\n',
}


@pytest.mark.parametrize("surface", _SURFACES)
@pytest.mark.parametrize("kind", list(_GIT))
def test_git_that_does_not_answer_any_one_question_is_said_once(
    surface: Callable[[Path, Path, pytest.MonkeyPatch], None],
    kind: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """As above: no question, the first, the second, the last one, and one that a
    second read would ask."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1")
    _stop_the_clock_of_git(monkeypatch)
    in_process = _Step(0, OSError()).call
    monkeypatch.setattr(_pdm_version_process, "call_in_own_process", in_process)
    _install_tracker(tmp_path / "site", monkeypatch)

    def run(lost: int) -> tuple[int, list[str], list[bytes]]:
        step = _Step(lost, subprocess.TimeoutExpired("git", 120))
        monkeypatch.setattr(vcs_ask, "run_timed", step.run)
        out = tmp_path / str(lost)
        out.mkdir()
        caplog.clear()
        surface(_repository(out / "p", _GIT[kind]), out, monkeypatch)
        lines = [record.getMessage() for record in caplog.records]
        said = [line for line in lines if "version-control-query cap; " in line]
        return step.calls, said, _sboms(out)

    asked, none_said, whole = run(0)
    assert not none_said
    # The version of an embed is the wheel's.
    of_project = surface in (_project_command, _project_library)
    assert (asked > 0) is (of_project or not kind.startswith("pdm"))
    for lost in sorted({1, 2, asked, asked + 1} - {0}):
        _calls, said, found = run(lost)
        assert len(said) == int(lost <= asked)
        assert (found != whole) == bool(said)


def test_git_that_does_not_answer_is_said_in_each_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    root = _repository(tmp_path / "p", _GIT["pdm-version"])
    for _run in range(2):
        step = _Step(1, subprocess.TimeoutExpired("git", 120))
        monkeypatch.setattr(vcs_ask, "run_timed", step.run)
        caplog.clear()
        _project_library(root, tmp_path, monkeypatch)
        (line,) = [record.getMessage() for record in caplog.records]
        assert line.endswith("version-control-query cap; version not recorded")


@pytest.mark.parametrize("surface", _SURFACES)
def test_a_repository_that_git_is_not_asked_about_is_said_once(
    surface: Callable[[Path, Path, pytest.MonkeyPatch], None],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Its settings start a filter: no version, which only a project's own SBOM
    would have from it."""
    root = _repository(tmp_path / "p", _GIT["pdm-version"])
    git(root, "config", "filter.f.clean", "cat")
    surface(root, tmp_path, monkeypatch)
    lines = [record.getMessage() for record in caplog.records]
    said = [line for line in lines if "with a filter in the Git settings" in line]
    assert len(said) == int(surface in (_project_command, _project_library))


def test_a_read_that_uses_no_version_asks_for_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``loom id`` reads the project for its settings only; no file is then
    searched for the version either."""
    module, toml = _LIMITS["pdm-version"]
    root = _project(tmp_path / "p", toml)
    (root / "__version__.py").write_bytes(b'__version__ = "9"\n')
    step = _Step(0, OSError())
    monkeypatch.setattr(f"{module}.call_in_own_process", step.call)
    command = ("id", "generate", root / "demo", "--project-dir", root)
    _command(monkeypatch, *command, "-o", tmp_path / "ids.json")
    assert read_project(root, version_used=False)[0].version is None
    assert not step.calls


def _said_of_dependencies(caplog: pytest.LogCaptureFixture) -> list[str]:
    lines = [record.getMessage() for record in caplog.records]
    return [line for line in lines if line.startswith("REQUIREMENT=")]


def test_a_dependency_over_a_cap_is_said_in_each_run_that_lists_it(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Once, though two of its tables are over it; and two projects of one process
    may each have it. An embed takes the dependencies from the wheel."""
    many = ",".join(f"!=3.{n}" for n in range(1025))
    wide = " || ".join(f">=3.{n},<3.{n}.5" for n in range(11))
    toml = (
        '[build-system]\nrequires = []\nbuild-backend = "poetry.core.masonry.api"\n'
        '[tool.poetry]\nname = "demo"\nversion = "1"\nauthors = ["A <a@b.example>"]\n'
        "[tool.poetry.dependencies]\n"
        f'a = [{{version = "1", python = "{wide}"}}, '
        f'{{version = "2", python = "{wide}"}}]\n'
        f'b = {{version = "{many}", python = "{many}"}}\n'
    )
    # poetry-core parses them all when it lists the files, which is its limit's.
    over = Mock(side_effect=TooLongError(stopped=True))
    monkeypatch.setattr(_discovery_run, "needs_process", lambda _code: True)
    monkeypatch.setattr(_discovery_run, "call_in_own_process", over)
    for name in ("one", "two"):
        out = tmp_path / name
        out.mkdir()
        root = _project(out / "p", toml)
        caplog.clear()
        _project_library(root, out, monkeypatch)
        said = [line.rpartition("; its ")[2] for line in _said_of_dependencies(caplog)]
        left = ["version constraint left out", "python marker left out"]
        assert said == ["marker kept as stated", *left]
    caplog.clear()
    read_project(root)  # a run of its own, though it reads the tables twice
    assert len(_said_of_dependencies(caplog)) == 3  # each loss once
    caplog.clear()
    _embed_batch(root, out, monkeypatch)
    assert not _said_of_dependencies(caplog)
