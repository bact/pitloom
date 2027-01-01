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
import sys
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any, Final, NamedTuple

import pytest

from pitloom.__main__ import main
from pitloom.assemble import generate_project_sbom
from pitloom.core import _discovery_run
from pitloom.core.own_process import ProcessEndedError, TooLongError
from pitloom.core.setup_cfg_length import VALUE_CHARACTERS
from pitloom.embed import EmbedFileCache, embed_wheel_sbom
from pitloom.extract.project import read_project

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
    command = ("project", root, "-o", out / "o.json", "--allow-build", "--offline")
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


# pylint: disable-next=too-few-public-methods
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


@pytest.mark.parametrize("surface", _SURFACES)
def test_a_setup_cfg_value_over_a_cap_is_said_once(
    surface: Callable[[Path, Path, pytest.MonkeyPatch], None],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The file has the same values for every read: one line for the metadata, and
    one for the list, in this run and in the next."""
    half = "a" * (VALUE_CHARACTERS // 2 + 1)
    toml = '[build-system]\nrequires = []\nbuild-backend = "setuptools.build_meta"\n'
    root = _project(tmp_path / "p", toml)
    (root / "setup.cfg").write_bytes(
        b"[metadata]\nname = demo\nversion = 1\nauthor = A\nurl = %(two)s\n"
        b"two = %(half)s%(half)s\nhalf = " + half.encode() + b"\n"
    )
    for run in ("first", "next"):
        (tmp_path / run).mkdir()
        caplog.clear()
        surface(root, tmp_path / run, monkeypatch)
        lines = [record.getMessage() for record in caplog.records]
        said = [
            line.rpartition("; ")[2] for line in lines if "interpolation cap" in line
        ]
        assert said == ["[metadata] url held as not stated", "file list not read"]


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
    """Once, though two of its tables are over it; and two projects of one
    process may each have it. An embed takes the
    dependencies from the wheel."""
    wide = " || ".join(f">=3.{n},<3.{n}.5" for n in range(11))
    toml = (
        '[build-system]\nrequires = []\nbuild-backend = "poetry.core.masonry.api"\n'
        '[tool.poetry]\nname = "demo"\nversion = "1"\nauthors = ["A <a@b.example>"]\n'
        "[tool.poetry.dependencies]\n"
        f'a = [{{version = "1", python = "{wide}"}}, '
        f'{{version = "2", python = "{wide}"}}]\n'
    )
    for name in ("one", "two"):
        out = tmp_path / name
        out.mkdir()
        root = _project(out / "p", toml)
        caplog.clear()
        _project_library(root, out, monkeypatch)
        (line,) = _said_of_dependencies(caplog)
        assert line.endswith("marker-simplification cap; its marker kept as stated")
    caplog.clear()
    read_project(root)  # a run of its own, though it reads the tables twice
    assert len(_said_of_dependencies(caplog)) == 1
    caplog.clear()
    _embed_batch(root, out, monkeypatch)
    assert not _said_of_dependencies(caplog)
