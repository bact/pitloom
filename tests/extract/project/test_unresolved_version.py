# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A version only a build computes: said once, with the setting that gives
it, and only when no source states a version.

See also: ``test_pyproject_dynamic.py`` (what is read without a build) and
``test_placeholder_version.py`` (a version stated as ``UNKNOWN``).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.extract.project import read_project
from pitloom.extract.project._unresolved_version import setuptools_version_setting

pytestmark = pytest.mark.platform

_DYNAMIC = '[project]\nname = "demo"\ndynamic = ["version"]\n'
_HATCH = '[build-system]\nbuild-backend = "hatchling.build"\n' + _DYNAMIC
_SETUPTOOLS = '[build-system]\nbuild-backend = "setuptools.build_meta"\n'
_FLIT = '[build-system]\nbuild-backend = "flit_core.buildapi"\n'
_PDM = '[build-system]\nbuild-backend = "pdm.backend"\n' + _DYNAMIC
_POETRY = (
    '[build-system]\nbuild-backend = "poetry_dynamic_versioning.backend"\n'
    '[tool.poetry]\nname = "demo"\nversion = "0.0.0"\n'
)
_PLUGIN = "[tool.poetry-dynamic-versioning]\nenable = "
_CFG = "[metadata]\nname = demo\n"
_COMPUTED = '"""Doc."""\n__version__ = str(1)\n'


def _project(folder: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return folder


def _generate(folder: Path, out: Path) -> str | None:
    """The version the SBOM of the project *folder* states."""
    generate_project_sbom(folder, output_path=out, offline=True)
    graph: list[dict[str, Any]] = json.loads(out.read_text("utf-8"))["@graph"]
    (package,) = [
        one
        for one in graph
        if one["type"] == "software_Package" and one["name"] == "demo"
    ]
    version: str | None = package.get("software_packageVersion")
    return version


def _version_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Every line about the version, whatever its code: file discovery, which
    fails in a project with no package, is another matter."""
    return [
        text
        for text in (record.getMessage() for record in caplog.records)
        if "ersion" in text and "file discovery" not in text
    ]


@pytest.mark.parametrize(
    ("files", "file", "setting"),
    [
        pytest.param(
            {"pyproject.toml": _HATCH + '[tool.hatch.version]\nsource = "vcs"\n'},
            "pyproject.toml",
            "[tool.hatch.version] source vcs",
            id="hatch-vcs",
        ),
        pytest.param(
            {"pyproject.toml": _HATCH + '[tool.hatch.version]\npath = "no.py"\n'},
            "pyproject.toml",
            "[tool.hatch.version]",
            id="hatch-path-missing",
        ),
        pytest.param(
            {"pyproject.toml": _HATCH},
            "pyproject.toml",
            "build-backend hatchling.build",
            id="hatch-no-table",
        ),
        pytest.param(
            {
                "pyproject.toml": _SETUPTOOLS
                + _DYNAMIC
                + '[tool.setuptools.dynamic]\nversion = {attr = "demo.__version__"}\n',
                "demo/__init__.py": _COMPUTED,
            },
            "pyproject.toml",
            "tool.setuptools.dynamic.version",
            id="setuptools-attr",
        ),
        pytest.param(
            {"pyproject.toml": _SETUPTOOLS + _DYNAMIC + "[tool.setuptools_scm]\n"},
            "pyproject.toml",
            "[tool.setuptools_scm]",
            id="setuptools-scm",
        ),
        pytest.param(
            {"pyproject.toml": _DYNAMIC},
            "pyproject.toml",
            "build-backend setuptools",
            id="no-build-system",
        ),
        pytest.param(
            {
                "pyproject.toml": _FLIT
                + '[project]\nname = "demo"\ndynamic = ["version", "description"]\n',
                "demo/__init__.py": _COMPUTED,
            },
            "pyproject.toml",
            "build-backend flit_core.buildapi",
            id="flit-computed",
        ),
        pytest.param(
            {"pyproject.toml": _PDM},
            "pyproject.toml",
            "build-backend pdm.backend",
            id="pdm-no-table",
        ),
        pytest.param(
            {"pyproject.toml": _POETRY + _PLUGIN + "true\n"},
            "pyproject.toml",
            "[tool.poetry-dynamic-versioning]",
            id="poetry-plugin",
        ),
        pytest.param(
            {"pyproject.toml": _POETRY.replace("0.0.0", "1.4.2") + _PLUGIN + "true\n"},
            "pyproject.toml",
            "[tool.poetry-dynamic-versioning]",
            id="poetry-plugin-backend",
        ),
        pytest.param(
            {
                "pyproject.toml": _SETUPTOOLS + _DYNAMIC,
                "setup.py": "from setuptools import setup\n"
                "setup(use_scm_version=True)\n",
            },
            "setup.py",
            "setup(use_scm_version=...)",
            id="setup-py-scm-beside",
        ),
        pytest.param(
            {
                "pyproject.toml": _HATCH,
                "PKG-INFO": "Metadata-Version: 2.4\nName: other\nVersion: 2.5.0\n",
                "setup.cfg": "[metadata]\nversion = 5.1\n",
            },
            "pyproject.toml",
            "build-backend hatchling.build",
            id="files-of-another-project-or-backend",
        ),
        pytest.param(
            {
                "pyproject.toml": _SETUPTOOLS + _DYNAMIC + "[tool.setuptools_scm]\n",
                "PKG-INFO": "Metadata-Version: 2.4\nName: demo\nVersion: UNKNOWN\n",
                "setup.cfg": "[metadata]\nversion = 5.1\n",
            },
            "pyproject.toml",
            "[tool.setuptools_scm]",
            id="placeholder-and-scm",
        ),
        pytest.param(
            {
                "pyproject.toml": _SETUPTOOLS + _DYNAMIC,
                "setup.cfg": "[metadata]\nversion = no version\n",
            },
            "pyproject.toml",
            "build-backend setuptools.build_meta",
            id="setup-cfg-invalid-version",
        ),
        pytest.param(
            {
                "setup.cfg": _CFG + "version = attr: demo.__version__\n",
                "demo/__init__.py": _COMPUTED,
            },
            "setup.cfg",
            "metadata.version",
            id="setup-cfg-attr",
        ),
        pytest.param(
            {
                "setup.cfg": _CFG,
                "pyproject.toml": _SETUPTOOLS + "[tool.setuptools-scm]\n",
            },
            "pyproject.toml",
            "[tool.setuptools-scm]",
            id="setup-cfg-scm",
        ),
        pytest.param(
            {
                "setup.py": "from setuptools import setup\n"
                'setup(name="demo", use_scm_version=True)\n'
            },
            "setup.py",
            "setup(use_scm_version=...)",
            id="setup-py-scm",
        ),
    ],
)
def test_a_version_only_a_build_computes_is_said_once(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    files: dict[str, str],
    file: str,
    setting: str,
) -> None:
    folder = _project(tmp_path / "p", files)
    with caplog.at_level(logging.INFO):
        assert _generate(folder, tmp_path / "a.json") is None
        assert _generate(folder, tmp_path / "b.json") is None
    (line,) = _version_lines(caplog)
    assert str(folder / file) in line
    assert f"dynamic version ({setting}) not read" in line


@pytest.mark.parametrize(
    ("files", "version"),
    [
        pytest.param(
            {
                "pyproject.toml": _HATCH + '[tool.hatch.version]\nsource = "vcs"\n',
                "demo.egg-info/PKG-INFO": "Metadata-Version: 2.1\nName: demo\n"
                "Version: 1.2.3\n",
            },
            "1.2.3",
            id="installed-metadata-states-it",
        ),
        pytest.param(
            {
                "pyproject.toml": _HATCH + '[tool.hatch.version]\npath = "v.py"\n',
                "v.py": '__version__ = "1.2.3"\n',
            },
            "1.2.3",
            id="read-from-the-file",
        ),
        pytest.param(
            {"pyproject.toml": _POETRY + _PLUGIN + "false\n"},
            "0.0.0",
            id="poetry-plugin-off",
        ),
        pytest.param(
            {"pyproject.toml": _POETRY.replace("0.0.0", "1.4.2") + _PLUGIN + "true\n"}
            | {"PKG-INFO": "Metadata-Version: 2.1\nName: demo\nVersion: 3.2.1\n"},
            "3.2.1",
            id="poetry-plugin-unpacked-sdist",
        ),
        pytest.param(
            {
                "pyproject.toml": _POETRY.replace("0.0.0", "1.4.2").replace(
                    "poetry_dynamic_versioning.backend", "poetry.core.masonry.api"
                )
                + _PLUGIN
                + "true\n"
            },
            "1.4.2",
            id="poetry-plugin-not-the-backend",
        ),
        pytest.param(
            {
                "pyproject.toml": _SETUPTOOLS + _DYNAMIC,
                "setup.cfg": "[metadata]\nversion = 5.1\n",
                "demo/__about__.py": '__version__ = "9"\n',
            },
            "5.1",
            id="setup-cfg-states-it",
        ),
        pytest.param(
            {
                "pyproject.toml": _SETUPTOOLS + _DYNAMIC,
                "setup.py": 'from setuptools import setup\nsetup(version="5.1")\n',
            },
            "5.1",
            id="setup-py-states-it",
        ),
        pytest.param(
            {
                "pyproject.toml": _HATCH + '[tool.hatch.version]\nsource = "vcs"\n',
                "PKG-INFO": "Metadata-Version: 2.4\nName: Demo\nVersion: 2.5.0\n",
            },
            "2.5.0",
            id="unpacked-sdist",
        ),
        pytest.param({"setup.cfg": _CFG}, None, id="setup-cfg-no-version"),
        pytest.param({"setup.cfg": _CFG + "version =\n"}, None, id="setup-cfg-blank"),
        pytest.param(
            {"setup.py": 'setup(name="demo", use_scm_version=False)\n'},
            None,
            id="setup-py-scm-off",
        ),
    ],
)
def test_nothing_is_said_of_a_version_stated_or_not_declared(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    files: dict[str, str],
    version: str | None,
) -> None:
    folder = _project(tmp_path / "p", files)
    with caplog.at_level(logging.INFO):
        assert _generate(folder, tmp_path / "a.json") == version
    assert not _version_lines(caplog)


@pytest.mark.parametrize(
    ("files", "text"),
    [
        pytest.param(
            {
                "pyproject.toml": _PDM
                + '[tool.pdm.version]\nsource = "call"\ngetter = "demo:get"\n'
            },
            "PDM version source call",
            id="pdm-call",
        ),
        pytest.param(
            {"pyproject.toml": _PDM + '[tool.pdm.version]\nsource = "file"\n'},
            "PDM dynamic version not resolved",
            id="pdm-failure",
        ),
        pytest.param(
            {"pyproject.toml": _FLIT + _DYNAMIC},
            "Flit dynamic metadata not resolved",
            id="flit-failure",
        ),
    ],
)
@pytest.mark.parametrize("quiet", [False, True])
def test_a_version_a_resolver_told_of_is_not_said_again(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    files: dict[str, str],
    text: str,
    quiet: bool,
) -> None:
    folder = _project(tmp_path / "p", files)
    with caplog.at_level(logging.INFO):
        metadata, _, _ = read_project(folder, quiet=quiet)
        assert metadata.unresolved_version is None
        assert bool(_version_lines(caplog)) is not quiet
        caplog.clear()
        _generate(folder, tmp_path / "a.json")
    (line,) = _version_lines(caplog)
    assert text in line


@pytest.mark.parametrize("project", ["", "[project]\nname = 'demo'\n"])
@pytest.mark.parametrize(
    ("backend", "enable", "stated", "read"),
    [
        ("poetry_dynamic_versioning.backend", "true", "1.4.2", None),
        ("poetry_dynamic_versioning.backend", "true", "0.0.0", None),
        ("poetry_dynamic_versioning.backend", "false", "0.0.0", "0.0.0"),
        ("poetry_dynamic_versioning.backend", "'yes'", "1.4.2", None),
        ("poetry_dynamic_versioning.backend", "'false'", "1.4.2", None),
        ("poetry_dynamic_versioning.backend", "1", "1.4.2", None),
        ("poetry_dynamic_versioning.backend", "''", "1.4.2", "1.4.2"),
        ("poetry_dynamic_versioning.backend", "0", "1.4.2", "1.4.2"),
        ("poetry.core.masonry.api", "true", "1.4.2", "1.4.2"),
        ("poetry.core.masonry.api", "true", "0", None),
        ("poetry.core.masonry.api", "true", "0.0.dev1+g1", None),
        ("poetry.core.masonry.api", "true", "0.0.1", "0.0.1"),
        ("poetry.core.masonry.api", "true", "0.0.x", "0.0.x"),
        ("poetry.core.masonry.api", "1", "0.0.0", None),
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_poetry_plugin_replaces_a_version_only_as_its_builds_do(
    tmp_path: Path,
    project: str,
    backend: str,
    enable: str,
    stated: str,
    read: str | None,
) -> None:
    text = _POETRY.replace("poetry_dynamic_versioning.backend", backend)
    text = text.replace("0.0.0", stated) + _PLUGIN + f"{enable}\n"
    text += project and f"{project}dynamic = ['version']\n"
    metadata, _, _ = read_project(_project(tmp_path, {"pyproject.toml": text}))
    setting = (str(tmp_path / "pyproject.toml"), "[tool.poetry-dynamic-versioning]")
    assert metadata.version == read
    if read is None:
        assert metadata.unresolved_version == setting


def test_the_poetry_plugin_backend_reads_what_poetry_core_reads(tmp_path: Path) -> None:
    """Its dependencies fill a ``[project]`` table, and it lists the files."""
    text = (
        _POETRY
        + 'description = "d"\n[tool.poetry.dependencies]\nrequests = "^2.31"\n'
        + "[project]\nname = 'demo'\ndynamic = ['version', 'dependencies']\n"
    )
    found = []
    for backend in ("poetry_dynamic_versioning.backend", "poetry.core.masonry.api"):
        stated = text.replace("poetry_dynamic_versioning.backend", backend)
        files = {"pyproject.toml": stated, "demo/__init__.py": ""}
        folder = _project(tmp_path / backend, files)
        version = _generate(folder, tmp_path / "a.json")
        graph = json.loads((tmp_path / "a.json").read_text("utf-8"))["@graph"]
        listed = {one["name"] for one in graph if one["type"] == "software_File"}
        found.append((version, read_project(folder)[0].dependencies, listed))
    assert found[0] == found[1]
    assert found[0][0] == "0.0.0" and "demo/__init__.py" in found[0][2]
    (requirement,) = found[0][1]
    assert requirement.startswith("requests")


def test_a_static_project_version_is_not_replaced(tmp_path: Path) -> None:
    text = _POETRY + _PLUGIN + "true\n[project]\nname = 'demo'\nversion = '1.4.2'\n"
    metadata, _, _ = read_project(_project(tmp_path, {"pyproject.toml": text}))
    assert metadata.version == "1.4.2"


@pytest.mark.parametrize("text", [None, "setup(", "x = 1\n"])
def test_a_setup_py_that_turns_no_scm_version_on(
    tmp_path: Path, text: str | None
) -> None:
    if text is not None:
        (tmp_path / "setup.py").write_text(text, encoding="utf-8")
    assert setuptools_version_setting(tmp_path, None, cfg_directive=False) is None


def test_two_projects_of_one_relative_path_are_each_told_of(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    for name in ("one", "two"):
        folder = _project(tmp_path / name, {"pyproject.toml": _HATCH})
        monkeypatch.chdir(folder)
        _generate(Path("."), tmp_path / "a.json")
    assert len(_version_lines(caplog)) == 2
