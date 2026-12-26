# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A requirement on the project itself naming extras it does not declare:
one line per entry, naming them, in an extra and in the base list, on every
route that reads the lists.

See also: :func:`pitloom.core.requirements.flatten_optional_dependencies`.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from pitloom.core.requirements import flatten_optional_dependencies
from pitloom.extract.project import read_project
from pitloom.extract.project.hatchling import metadata_from_hatchling

from ..._code_records import coded
from ..conftest import write_pyproject

pytestmark = pytest.mark.platform  # reads project files

_HATCH = '[build-system]\nrequires=["hatchling"]\nbuild-backend="hatchling.build"\n'
_PROJECT = '[project]\nname="demo"\nversion="1.0"\n'
_IN_EXTRA = (
    "extra 'a' entry 'demo[b,nope,zip]' (optional-dependencies): names extras "
    "the project does not declare: 'nope', 'zip'; those extras skipped"
)


def _in_base(table: str, entry: str = "demo[nope]") -> str:
    return (
        f"dependency '{entry}' ({table}): names an extra the project does not "
        "declare: 'nope'; that extra skipped"
    )


_CASES = {
    "extra": (
        _HATCH + _PROJECT + "[project.optional-dependencies]\n"
        'a=["demo[nope,zip,b]", "demo[zip,nope,b]"]\nb=[]\n',
        [_IN_EXTRA],
    ),
    "base": (
        _HATCH + _PROJECT + 'dependencies=["demo[nope]", "Demo[Nope]"]\n',
        [_in_base("dependencies")],
    ),
    "both": (
        _HATCH + _PROJECT + 'dependencies=["demo[nope]"]\n'
        '[project.optional-dependencies]\na=["demo[zip]"]\n',
        [
            "extra 'a' entry 'demo[zip]' (optional-dependencies): names an extra "
            "the project does not declare: 'zip'; that extra skipped",
            _in_base("dependencies"),
        ],
    ),
    "declared": (
        _HATCH + _PROJECT + 'dependencies=["demo[a]", "demo", "other[nope]"]\n'
        "[project.optional-dependencies]\na=[]\n",
        [],
    ),
}


def _directory(tmp_path: Path, pyproject: str) -> Path:
    write_pyproject(tmp_path, pyproject)
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "__init__.py").write_bytes(b"")
    return tmp_path


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    found = [m for code, m in coded(caplog) if code == "requirement-invalid"]
    caplog.clear()
    return found


@pytest.mark.parametrize("case", list(_CASES))
def test_library_and_cli(
    case: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    pyproject, expected = _CASES[case]
    project = _directory(tmp_path, pyproject)
    caplog.set_level(logging.WARNING)
    generate_project_sbom(project, offline=True)
    assert _said(caplog) == expected

    monkeypatch.setattr(
        "sys.argv", ["loom", "project", str(project), "--offline", "-o", "-"]
    )
    assert __main__.main() == 0
    json.loads(capsys.readouterr().out)
    assert _said(caplog) == expected


# Hatchling itself refuses an extra naming an extra that is not declared.
@pytest.mark.parametrize("case", ["base", "declared"])
def test_hatchling_hook(
    case: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    pyproject, expected = _CASES[case]
    project = _directory(tmp_path, pyproject)
    manager_module = pytest.importorskip("hatchling.plugin.manager")
    core_module = pytest.importorskip("hatchling.metadata.core")
    hatch = core_module.ProjectMetadata(str(project), manager_module.PluginManager())
    caplog.set_level(logging.WARNING)
    metadata_from_hatchling(hatch, project)
    assert _said(caplog) == expected


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (
            {
                "setup.cfg": "[metadata]\nname=demo\nversion=1.0\n[options]\n"
                "install_requires=\n    demo[nope]\n    not a requirement\n"
            },
            [_in_base("install_requires")],
        ),
        (
            {
                "setup.py": "from setuptools import setup\n"
                "setup(name='demo', version='1.0', "
                "install_requires=['demo[nope]'])\n"
            },
            [_in_base("install_requires")],
        ),
        (
            {
                "pyproject.toml": _PROJECT + 'dependencies=["demo[nope]"]\n'
                "[tool.poetry.dependencies]\n"
            },
            [_in_base("dependencies")],
        ),
        (
            {
                "pyproject.toml": '[tool.poetry]\nname="demo"\nversion="1.0"\n'
                "[tool.poetry.dependencies]\n"
                'demo={version="*",extras=["nope"]}\n'
            },
            [_in_base("Poetry")],
        ),
        # [project] lists are used, so Poetry's are checked with its extras.
        (
            {
                "pyproject.toml": _PROJECT + 'dynamic=["dependencies"]\n'
                "[project.optional-dependencies]\ndev=[]\n"
                "[tool.poetry.dependencies]\n"
                'demo={version="*",extras=["dev"]}\n'
            },
            [],
        ),
        # Which extras a build hook would declare is not known.
        (
            {
                "pyproject.toml": _HATCH
                + _PROJECT
                + 'dynamic=["optional-dependencies"]\ndependencies=["demo[nope]"]\n'
            },
            [],
        ),
    ],
    ids=[
        "setup-cfg",
        "setup-py",
        "project-empty-poetry",
        "poetry-only",
        "project-extras-poetry-dependencies",
        "extras-dynamic-unread",
    ],
)
def test_the_base_list_of_each_reader(
    files: dict[str, str],
    expected: list[str],
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    for name, text in files.items():
        (tmp_path / name).write_bytes(text.encode("utf-8"))
    caplog.set_level(logging.WARNING)
    read_project(tmp_path)
    said = [m for m in _said(caplog) if "does not declare" in m]
    assert said == expected


@pytest.mark.parametrize("quiet", [False, True], ids=["warns", "quiet"])
def test_the_base_list_is_checked_only_when_named(
    quiet: bool, caplog: pytest.LogCaptureFixture
) -> None:
    base: Any = ["demo[nope]"]
    caplog.set_level(logging.WARNING)
    assert flatten_optional_dependencies(base, None, "demo", source="x") == base
    assert not caplog.records
    flat = flatten_optional_dependencies(
        base, None, "demo", source="x", base_source="y", quiet=quiet
    )
    assert flat == base
    assert _said(caplog) == ([] if quiet else [_in_base("y")])
