# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2027-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ``setup.py`` over the cap of a project file: an error where it alone can
name the project, else a ``WARNING:`` and the read goes on without it.

See also: tests/core/test_project_file.py (the cap) and
test_setuptools_hostile.py (other input that must not stop a read).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core import _models_wheel_setuptools as wheel_setuptools
from pitloom.core import project_file
from pitloom.core.discovery_limit import one_run
from pitloom.extract.project import _package_dir, _unresolved_version, read_project
from pitloom.extract.project.setuptools_py import read_setup_py
from pitloom.messages import code_of
from tests._fifo import CAN_FIFO, call_beside_fifo
from tests.extract.conftest import make_hook, staged_sbom

pytestmark = pytest.mark.platform

_SETUP_PY = (
    "from setuptools import setup\n"
    "setup(name='demo', version='2.0', install_requires=['six'],\n"
    "      packages=['demo'], package_dir={'': 'src'}, use_scm_version=True)\n"
    # longer than each other file here, also with the line ends of Windows
    f"# {'x' * 200}\n"
)
_SETUPTOOLS = (
    "[build-system]\nrequires = ['setuptools']\n"
    "build-backend = 'setuptools.build_meta'\n[project]\nname = 'demo'\n"
)


@pytest.fixture(name="project")
def _project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A project whose ``setup.py`` is one byte over the cap."""
    (tmp_path / "setup.py").write_bytes(_SETUP_PY.encode())
    monkeypatch.setattr(project_file, "PROJECT_FILE_MAX_BYTES", len(_SETUP_PY) - 1)
    return tmp_path


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [getattr(record, "pitloom_code", "") for record in caplog.records]


@pytest.mark.parametrize(
    "setup_cfg", [None, "[metadata]\nversion = 1.0\n"], ids=["alone", "no-name-in-cfg"]
)
def test_it_is_an_error_where_nothing_else_names_the_project(
    project: Path, setup_cfg: str | None
) -> None:
    if setup_cfg is not None:
        (project / "setup.cfg").write_text(setup_cfg, encoding="utf-8")
    for read in (read_project, read_setup_py) if setup_cfg is None else (read_project,):
        with pytest.raises(ValueError, match="project-file cap") as caught:
            read(project)
        assert code_of(caught.value) == "over-cap"


def test_setup_cfg_names_the_project_without_it(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (project / "setup.cfg").write_text(
        "[metadata]\nname = demo\nversion = 1.0\n", encoding="utf-8"
    )
    metadata, _, _ = read_project(project)
    assert (metadata.name, metadata.version) == ("demo", "1.0")
    assert _codes(caplog) == ["over-cap"]
    assert caplog.records[0].levelno == logging.WARNING


def test_a_dynamic_field_of_pyproject_goes_on_without_it(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (project / "pyproject.toml").write_text(
        _SETUPTOOLS + "version = '1.0'\ndynamic = ['dependencies']\n", encoding="utf-8"
    )
    metadata, _, _ = read_project(project)
    assert metadata.dependencies == []
    assert _codes(caplog) == ["over-cap"]


@pytest.mark.parametrize(
    ("file", "text", "version"),
    [
        ("setup.cfg", "[metadata]\nversion = 1.0\n", "1.0"),
        ("PKG-INFO", "Metadata-Version: 2.1\nName: demo\nVersion: 9.9\n", "9.9"),
        ("other.txt", "", None),
    ],
    ids=["setup-cfg", "pkg-info", "none"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_version_another_file_gives_for_it_is_said(
    project: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    file: str,
    text: str,
    version: str | None,
) -> None:
    (project / file).write_text(text, encoding="utf-8")
    (project / "pyproject.toml").write_text(
        _SETUPTOOLS + "dynamic = ['version', 'dependencies']\n", encoding="utf-8"
    )
    assert read_project(project)[0].version == version
    assert _codes(caplog) == ["over-cap"]
    caplog.clear()
    monkeypatch.setattr(project_file, "PROJECT_FILE_MAX_BYTES", len(_SETUP_PY))
    assert read_project(project)[0].version == "2.0"
    assert "over-cap" not in _codes(caplog)


def test_the_readers_of_one_keyword_take_it_as_not_known(
    project: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Each answers from the file within the cap."""
    # pylint: disable=protected-access
    keywords = _package_dir._from_setup_py
    uses_scm = _unresolved_version._uses_scm_keyword
    unknown = _package_dir._ALL_UNKNOWN
    assert keywords(project) == unknown
    assert _codes(caplog) == ["over-cap"]
    assert not uses_scm(project / "setup.py")
    assert _codes(caplog) == ["over-cap"] * 2
    monkeypatch.setattr(project_file, "PROJECT_FILE_MAX_BYTES", len(_SETUP_PY))
    assert keywords(project) != unknown
    assert uses_scm(project / "setup.py")


def test_file_discovery_says_it_once_and_goes_on(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (project / "demo").mkdir()
    (project / "demo" / "__init__.py").touch()
    (project / "pyproject.toml").write_text(
        _SETUPTOOLS + "version = '1.0'\n[tool.setuptools]\npackages = ['demo']\n",
        encoding="utf-8",
    )
    with one_run():
        for _ in range(2):
            files = wheel_setuptools.discover(project)
            assert files is not None
            assert [file.distribution_path for file in files] == ["demo/__init__.py"]
    (record,) = caplog.records
    assert "project-file cap for file discovery; not read" in record.getMessage()


def test_a_hatchling_build_does_not_read_it(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (project / "demo").mkdir()
    (project / "demo" / "__init__.py").touch()
    (project / "pyproject.toml").write_text(
        "[build-system]\nrequires = ['hatchling']\n"
        "build-backend = 'hatchling.build'\n"
        "[project]\nname = 'demo'\nversion = '1.0'\n",
        encoding="utf-8",
    )
    hook = make_hook(str(project), {})
    build_data: dict[str, object] = {}
    hook.initialize("standard", build_data)
    staged = staged_sbom(build_data)
    assert staged is not None and staged.is_file()
    hook.finalize("standard", build_data, "")
    assert "over-cap" not in _codes(caplog)


@pytest.mark.skipif(not CAN_FIFO, reason="needs a FIFO")
def test_a_fifo_is_no_setup_py_that_turns_an_scm_on(tmp_path: Path) -> None:
    """It is never opened, which would wait for a writer."""
    path = tmp_path / "setup.py"
    # pylint: disable-next=protected-access
    uses_scm = _unresolved_version._uses_scm_keyword
    assert call_beside_fifo(path, lambda: uses_scm(path)) == (False, [False])
