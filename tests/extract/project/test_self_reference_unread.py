# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project's self-reference in its base list is said only when every extra
could be read, and then on each reader's route.

See also: ``test_self_reference_lines.py``.
"""

from __future__ import annotations

import io
import logging
import tarfile
from pathlib import Path

import pytest

from pitloom.core.requirements import flatten_optional_dependencies
from pitloom.extract.project import read_project
from pitloom.extract.project.hatchling import metadata_from_hatchling

from ..._code_records import coded

pytestmark = pytest.mark.platform  # reads project files

_PROJECT = '[project]\nname="demo"\nversion="1.0"\n'
_SETUP = "from setuptools import setup\n"
_CFG = "[metadata]\nname=demo\nversion=1.0\n"
_DYNAMIC = (
    '[build-system]\nrequires=["setuptools"]\n'
    'build-backend="setuptools.build_meta"\n'
    + _PROJECT
    + 'dynamic=["dependencies","optional-dependencies"]\n'
    '[tool.setuptools.dynamic]\ndependencies={file="base.txt"}\n'
)


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [m for _, m in coded(caplog) if "does not declare" in m]


def _read(
    files: dict[str, str], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> list[str]:
    for name, text in files.items():
        (tmp_path / name).write_bytes(text.encode("utf-8"))
    caplog.set_level(logging.WARNING)
    read_project(tmp_path)
    return _lines(caplog)


@pytest.mark.parametrize(
    "files",
    [
        {
            "setup.py": _SETUP + "def f(): return {'a': ['x']}\n"
            "setup(name='demo', version='1', install_requires=['demo[a]'], "
            "extras_require=f())\n"
        },
        {
            "setup.py": _SETUP + "kw = {'extras_require': {'a': []}}\n"
            "setup(name='demo', version='1', install_requires=['demo[a]'], **kw)\n"
        },
        {
            "setup.py": _SETUP + "setup(name='demo', version='1', "
            "install_requires=['demo[a]'], "
            "extras_require={'a': sorted(['x']), 'b': ['y']})\n"
        },
        {
            "setup.cfg": _CFG + "[options]\ninstall_requires=\n    demo[a]\n"
            "[options.extras_require]\nb=y\n",
            "setup.py": _SETUP + "def f(): return {}\nsetup(extras_require=f())\n",
        },
        {
            "pyproject.toml": _DYNAMIC + 'optional-dependencies.a={attr="x.y"}\n'
            'optional-dependencies.b={file="base.txt"}\n',
            "base.txt": "demo[a]\n",
        },
    ],
    ids=["computed", "kwargs", "computed-value", "cfg-and-computed", "dynamic-attr"],
)
def test_nothing_is_said_when_an_extra_was_not_read(
    files: dict[str, str], tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    assert not _read(files, tmp_path, caplog)


@pytest.mark.parametrize(
    ("files", "table"),
    [
        (
            {
                "pyproject.toml": _DYNAMIC
                + 'optional-dependencies.b={file="extra.txt"}\n',
                "base.txt": "demo[nope]\n",
                "extra.txt": "y\n",
            },
            "tool.setuptools.dynamic.dependencies",
        ),
        (
            {
                "pyproject.toml": _PROJECT
                + 'dynamic=["readme"]\ndependencies=["demo[nope]"]\n'
            },
            "dependencies",
        ),
        (
            {
                "setup.py": _SETUP + "setup(name='demo', version='1', "
                "extras_require={\":python_version<'4'\": ['demo[nope]']})\n"
            },
            "extras_require",
        ),
        # [project] states no list: only Poetry's line.
        (
            {
                "pyproject.toml": _PROJECT + "[tool.poetry.dependencies]\n"
                'demo={version="*",extras=["nope"]}\n'
            },
            "Poetry",
        ),
    ],
    ids=["extras-from-file", "other-dynamic", "marker-key", "poetry-fills"],
)
def test_the_line_names_the_table_of_the_entry(
    files: dict[str, str],
    table: str,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    (line,) = _read(files, tmp_path, caplog)
    assert f"({table}):" in line


def test_an_unused_poetry_list_is_not_checked(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    pyproject = (
        _PROJECT + 'dynamic=["dependencies"]\n'
        '[tool.setuptools.dynamic]\ndependencies={file="base.txt"}\n'
        "[tool.poetry.dependencies]\n"
        'demo={version="*",extras=["zz"]}\n'
    )
    files = {"pyproject.toml": pyproject, "base.txt": "y\n"}
    assert not _read(files, tmp_path, caplog)


@pytest.mark.parametrize("dynamic", [False, True], ids=["static", "dynamic-extras"])
def test_the_sdist_route(
    dynamic: bool, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    text = _PROJECT + 'dependencies=["demo[nope]"]\n'
    if dynamic:
        text += 'dynamic=["optional-dependencies"]\n'
    sdist = tmp_path / "demo-1.0.tar.gz"
    data = text.encode("utf-8")
    with tarfile.open(sdist, "w:gz") as archive:
        info = tarfile.TarInfo("demo-1.0/pyproject.toml")
        info.size = len(data)
        archive.addfile(info, io.BytesIO(data))
    caplog.set_level(logging.WARNING)
    read_project(sdist)
    assert len(_lines(caplog)) == (0 if dynamic else 1)


@pytest.mark.parametrize(
    ("base", "extras", "name", "expected"),
    [
        (["not a requirement", "demo[nope]"], {}, "demo", ["demo[nope]"]),
        (["demo[nope]", "demo [nope]", "Demo[NOPE]"], {}, "demo", ["demo[nope]"]),
        (["My_Demo[nope]"], {}, "my-demo", ["My_Demo[nope]"]),
        (["demo[No_Pe]"], {"no-pe": []}, "demo", []),
        ([], {"z": ["demo[n]"], "a": ["demo[m]"]}, "demo", ["demo[m]", "demo[n]"]),
    ],
    ids=["after-invalid", "spellings", "project-name", "extra-name", "extras-sorted"],
)
def test_entries_are_compared_the_ecosystem_way(
    base: list[str],
    extras: dict[str, list[str]],
    name: str,
    expected: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)
    flatten_optional_dependencies(base, extras, name, source="x", base_source="y")
    lines = _lines(caplog)
    assert len(lines) == len(expected)
    assert all(
        f"'{entry}'" in line for entry, line in zip(expected, lines, strict=True)
    )


def test_the_hatchling_route_names_poetry_when_it_fills_the_list(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    text = _PROJECT + '[tool.poetry.dependencies]\ndemo={version="*",extras=["no"]}\n'
    (tmp_path / "pyproject.toml").write_bytes(text.encode("utf-8"))
    manager_module = pytest.importorskip("hatchling.plugin.manager")
    core_module = pytest.importorskip("hatchling.metadata.core")
    hatch = core_module.ProjectMetadata(str(tmp_path), manager_module.PluginManager())
    caplog.set_level(logging.WARNING)
    metadata_from_hatchling(hatch, tmp_path)
    (line,) = _lines(caplog)
    assert "(Poetry):" in line
