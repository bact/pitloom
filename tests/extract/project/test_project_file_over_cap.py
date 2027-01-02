# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2027-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A ``pyproject.toml`` or ``setup.cfg`` over the cap of a project file: an
error where the metadata comes from it, else a ``WARNING:`` and the read goes
on without it.

See also: test_setup_py_over_cap.py (``setup.py``) and
tests/core/test_project_file.py (the cap).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

from pitloom.core import _models_wheel as models_wheel
from pitloom.core import _models_wheel_dispatch as dispatch
from pitloom.core import project_file
from pitloom.core.config import read_pitloom_config
from pitloom.core.config_cascade import load_config_file
from pitloom.core.discovery_limit import FileListNotReadError, one_run
from pitloom.core.setup_cfg_length import refuse_overlong_values
from pitloom.extract.lock import _lock_io, pdm, uv
from pitloom.extract.project import _package_dir, _setup_cfg_directives, read_project
from pitloom.extract.project._pyproject_license import unread_license_file
from pitloom.extract.project.setuptools import read_pyproject_toml
from pitloom.extract.project.setuptools_cfg import read_setup_cfg
from pitloom.messages import code_of
from tests.extract.conftest import make_hook, staged_sbom

pytestmark = pytest.mark.platform

_CAP = 400
_FILL = "# " + "x" * _CAP + "\n"
_SETUPTOOLS = (
    "[build-system]\nrequires = ['setuptools']\n"
    "build-backend = 'setuptools.build_meta'\n"
)
_HATCHLING = (
    "[build-system]\nrequires = ['hatchling']\nbuild-backend = 'hatchling.build'\n"
)
_STATIC = "[project]\nname = 'demo'\nversion = '3.0'\n"
_DYNAMIC = "[project]\nname = 'demo'\ndynamic = ['version', 'dependencies']\n"
_CFG = "[metadata]\nname = demo\nversion = 1.0\n"
_PY = "from setuptools import setup\nsetup(name='demo', version='2.0')\n"
_PKG_INFO = "Metadata-Version: 2.1\nName: demo\nVersion: 9.9\n"

#: Of each backend what it requires, its module and how it lists ``other``.
_LISTS = {
    "flit": ("flit_core", "flit_core.buildapi", "[tool.flit.module]\nname='other'\n"),
    "hatchling": (
        "hatchling",
        "hatchling.build",
        "[tool.hatch.build.targets.wheel]\npackages=['other']\n",
    ),
    "setuptools": (
        "setuptools",
        "setuptools.build_meta",
        "[tool.setuptools]\npackages=['other']\n",
    ),
}

_Write = Callable[..., Path]


@pytest.fixture(name="write")
def _write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> _Write:
    """Write the project *files* under the cap :data:`_CAP`."""
    monkeypatch.setattr(project_file, "PROJECT_FILE_MAX_BYTES", _CAP)

    def write(files: dict[str, str]) -> Path:
        (tmp_path / "demo").mkdir(exist_ok=True)
        (tmp_path / "demo" / "__init__.py").write_bytes(b"")
        for name, text in files.items():
            (tmp_path / name).write_bytes(text.encode())
        return tmp_path

    return write


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [getattr(record, "pitloom_code", "") for record in caplog.records]


@pytest.mark.parametrize(
    ("files", "named"),
    [
        ({"pyproject.toml": _SETUPTOOLS + _STATIC + _FILL}, "pyproject.toml"),
        ({"pyproject.toml": _HATCHLING + _STATIC + _FILL}, "pyproject.toml"),
        (
            {"pyproject.toml": _SETUPTOOLS + _FILL, "setup.cfg": _CFG},
            "pyproject.toml",
        ),
        ({"setup.cfg": _CFG + _FILL}, "setup.cfg"),
        ({"setup.cfg": _CFG + _FILL, "setup.py": _PY}, "setup.cfg"),
        ({"pyproject.toml": _SETUPTOOLS, "setup.cfg": _CFG + _FILL}, "setup.cfg"),
    ],
    ids=["toml", "hatch", "toml-beside-cfg", "cfg", "cfg-beside-py", "cfg-fallback"],
)
def test_it_is_an_error_where_the_metadata_comes_from_it(
    write: _Write, files: dict[str, str], named: str
) -> None:
    with pytest.raises(ValueError, match="project-file cap") as caught:
        read_project(write(files))
    assert code_of(caught.value) == "over-cap"
    assert named in str(caught.value)


@pytest.mark.parametrize("read", [read_pitloom_config, load_config_file])
def test_it_is_an_error_where_the_settings_come_from_it(
    write: _Write, read: Callable[[Path], object]
) -> None:
    project = write({"pyproject.toml": "[tool.pitloom]\n" + _FILL})
    with pytest.raises(ValueError, match="project-file cap") as caught:
        read(project / "pyproject.toml")
    assert code_of(caught.value) == "over-cap"
    assert "for the configuration; not read" in str(caught.value)


@pytest.mark.parametrize(
    ("beside", "version", "within"),
    [
        ({"setup.py": _PY}, "2.0", "2.0"),
        ({"PKG-INFO": _PKG_INFO}, "9.9", "1.0"),
        ({}, None, "1.0"),
    ],
    ids=["setup-py", "pkg-info", "none"],
)
def test_a_version_another_file_gives_for_setup_cfg_is_said(
    write: _Write,
    caplog: pytest.LogCaptureFixture,
    beside: dict[str, str],
    version: str | None,
    within: str,
) -> None:
    toml = {"pyproject.toml": _SETUPTOOLS + _DYNAMIC}
    cfg = "[metadata]\nversion = 1.0\n"
    project = write({**toml, **beside, "setup.cfg": cfg + _FILL})
    assert read_project(project)[0].version == version
    assert _codes(caplog) == ["over-cap"]
    assert caplog.records[0].levelno == logging.WARNING
    caplog.clear()
    write({"setup.cfg": cfg})
    assert read_project(project)[0].version == within
    assert "over-cap" not in _codes(caplog)


def test_the_folders_of_setup_cfg_are_then_not_known(
    write: _Write, caplog: pytest.LogCaptureFixture
) -> None:
    # pylint: disable=protected-access
    project = write({"setup.cfg": _CFG + _FILL, "pyproject.toml": _STATIC + _FILL})
    assert _package_dir._read_cfg(project) is None
    assert _package_dir._read_pyproject(project) == {}
    assert read_pyproject_toml(project) is None
    assert _codes(caplog) == ["over-cap"] * 3
    write({"setup.cfg": _CFG, "pyproject.toml": _STATIC})
    assert _package_dir._read_cfg(project) is not None
    assert _package_dir._read_pyproject(project) == read_pyproject_toml(project) != {}


def test_no_file_list_is_read_past_such_a_setup_cfg(
    write: _Write, caplog: pytest.LogCaptureFixture
) -> None:
    """The list another rule gives would pass for the project's."""
    project = write({"setup.cfg": _CFG + _FILL})
    with pytest.raises(FileListNotReadError, match="byte limit 400"):
        refuse_overlong_values(models_wheel.log, project / "setup.cfg")
    assert _codes(caplog) == ["over-cap"]
    write({"setup.cfg": _CFG})
    refuse_overlong_values(models_wheel.log, project / "setup.cfg")


@pytest.mark.parametrize("backend", sorted(_LISTS))
def test_no_file_list_is_read_past_such_a_pyproject(
    write: _Write, caplog: pytest.LogCaptureFixture, backend: str
) -> None:
    """The caller gives the metadata, so nothing stopped at the file before."""
    requires, module, table = _LISTS[backend]
    text = (
        f"[build-system]\nrequires = ['{requires}']\nbuild-backend = '{module}'\n"
        f"{_STATIC}description = 'd'\n{table}"
    )
    project = write({"pyproject.toml": text + _FILL, "setup.py": _PY})
    (project / "other").mkdir()
    (project / "other" / "__init__.py").write_bytes(b"")
    with pytest.raises(FileListNotReadError, match="byte limit 400"):
        dispatch._discover_included_files(project)  # pylint: disable=protected-access
    assert [record.getMessage().split("; ")[-1] for record in caplog.records] == [
        "file list not read"
    ]
    write({"pyproject.toml": text})
    # pylint: disable-next=protected-access
    files, cleanup = dispatch._discover_included_files(project)
    cleanup()
    assert [file.distribution_path for file in files] == ["other/__init__.py"]


@pytest.mark.parametrize("module", [uv, pdm])
def test_a_lock_is_read_without_it(
    write: _Write, caplog: pytest.LogCaptureFixture, module: ModuleType
) -> None:
    # pylint: disable=protected-access
    read = module._expected_project_name if module is uv else module._declared_extras
    text = _STATIC + "[project.optional-dependencies]\nx = []\n"
    project = write({"pyproject.toml": text + _FILL})
    assert not read(project)
    assert _codes(caplog) == ["over-cap"]
    write({"pyproject.toml": text})
    assert read(project) == ("demo" if module is uv else {"x"})


def test_its_licence_file_is_then_not_looked_for(write: _Write) -> None:
    text = "[project]\nname = 'demo'\nlicense = {file = 'T'}\n"
    pointer = "version https://git-lfs.github.com/spec/v1\noid sha256:"
    pointer += "0" * 64 + "\nsize 9\n"
    project = write({"pyproject.toml": text + _FILL, "T": pointer})
    assert unread_license_file(project) is None
    write({"pyproject.toml": text})
    assert unread_license_file(project) is not None


def _read_cfg(project: Path) -> None:
    # pylint: disable-next=protected-access
    assert _package_dir._read_cfg(project) is None


def _list_files(project: Path) -> None:
    with pytest.raises(FileListNotReadError):
        dispatch._pyproject_of_listing(project)  # pylint: disable=protected-access


@pytest.mark.parametrize(
    "read",
    [
        lambda project: (
            read_pyproject_toml(project) or _lock_io.load_pyproject_beside(project)
        ),
        _read_cfg,
        _list_files,
    ],
    ids=["toml-and-lock", "cfg", "file-list"],
)
def test_it_is_said_once_in_a_run_for_each_project(
    write: _Write,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    read: Callable[[Path], object],
) -> None:
    """One project, however its path is written, is one; another is another."""
    spaces = "[metadata]\nname = a" + " " * 17_000 + "b\n"
    project = write({"pyproject.toml": _FILL})
    monkeypatch.setattr(project_file, "PROJECT_FILE_MAX_BYTES", 20_000)
    other = project / "other"
    other.mkdir()
    for folder in (project, other):
        (folder / "pyproject.toml").write_bytes(b"#" * 20_001)
        (folder / "setup.cfg").write_bytes(spaces.encode())
    monkeypatch.chdir(project)
    with one_run():
        for path in (project, Path(), project, other, Path("other")):
            read(path)
    assert _codes(caplog) == ["over-cap"] * 2


def test_a_lock_file_over_its_own_cap_is_said_once_in_a_run(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_lock_io, "FETCH_MAX_BYTES", 400)
    (tmp_path / "other").mkdir()
    locks = [tmp_path / name for name in ("uv.lock", "pdm.lock", "other/uv.lock")]
    for lock in locks:
        lock.write_bytes(_FILL.encode())
    monkeypatch.chdir(tmp_path)
    with one_run():
        for path in (*locks, Path("uv.lock")):
            assert _lock_io.load_lock_toml(path) is None
    assert _codes(caplog) == ["over-cap"] * 3


def test_each_use_of_each_file_is_said(
    write: _Write, caplog: pytest.LogCaptureFixture
) -> None:
    """Of two files over the cap, read for a version and then for the files."""
    project = write({"pyproject.toml": _SETUPTOOLS + _DYNAMIC})
    (project / "setup.cfg").write_text(_CFG + _FILL, encoding="utf-8")
    (project / "setup.py").write_text(_PY + _FILL, encoding="utf-8")
    with one_run():
        read_project(project)
        (project / "setup.cfg").unlink()  # one over the cap ends the listing
        models_wheel.get_wheel_files(project)
    said = [
        record.getMessage().split(f"{project}{os.sep}")[1] for record in caplog.records
    ]
    cap = f"larger than the {_CAP}-byte project-file cap"
    assert said == [
        f"setup.cfg: {cap} for the project metadata; not read",
        f"setup.py: {cap} for the project metadata; not read",
        f"setup.py: {cap} for file discovery; not read",
    ]


def test_a_lock_asks_for_no_more_of_it_than_tells_it_is_over(
    write: _Write, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[int] = []

    def read(path: Path, *, most: int) -> bytes:
        asked.append(most)
        return path.read_bytes()

    project = write({"pyproject.toml": _STATIC})
    monkeypatch.setattr(_lock_io, "read_lock_bytes", read)
    assert _lock_io.load_pyproject_beside(project) is not None
    assert asked == [_CAP]
    monkeypatch.undo()
    (project / "pyproject.toml").write_bytes(b"#" * 3 * _CAP)
    raw = _lock_io.read_lock_bytes(project / "pyproject.toml", most=_CAP)
    assert len(raw) == _CAP + 1


@pytest.mark.parametrize("quiet", [False, True])
@pytest.mark.parametrize(
    "files",
    [
        {"setup.cfg": _CFG, "setup.py": _PY + _FILL},
        {
            "pyproject.toml": _SETUPTOOLS + _DYNAMIC,
            "setup.cfg": f"[metadata]\nversion = 1{' ' * 17_000}.0\n",
        },
    ],
    ids=["setup-py", "white-space"],
)
def test_it_is_said_where_another_file_names_the_project(
    write: _Write,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    files: dict[str, str],
    quiet: bool,
) -> None:
    project = write(files)
    if "pyproject.toml" in files:
        monkeypatch.setattr(project_file, "PROJECT_FILE_MAX_BYTES", 20_000)
    with one_run():
        assert read_project(project, quiet=quiet)[0].name == "demo"
    assert _codes(caplog).count("over-cap") == 1


@pytest.mark.parametrize("end", ["\n", "\r\n", "\r"], ids=["lf", "crlf", "cr"])
def test_the_line_ends_of_setup_cfg_are_read_as_text(write: _Write, end: str) -> None:
    project = write({"setup.cfg": (_CFG + "description = a\n  b\n").replace("\n", end)})
    metadata, _ = read_setup_cfg(project)
    assert (metadata.version, metadata.description) == ("1.0", "a\nb")


def test_a_hook_build_reads_it_whatever_its_size(
    write: _Write, caplog: pytest.LogCaptureFixture
) -> None:
    """Hatchling has read the file before the hook runs: a build that works
    without the hook works with it, settings included."""
    settings = "[tool.pitloom]\nsbom-basename = 'chosen'\n"
    project = write({"pyproject.toml": _HATCHLING + _STATIC + settings + _FILL})
    hook = make_hook(str(project), {})
    build_data: dict[str, object] = {}
    hook.initialize("standard", build_data)
    staged = staged_sbom(build_data)
    assert staged is not None and staged.name.startswith("chosen")
    hook.finalize("standard", build_data, "")
    assert "over-cap" not in _codes(caplog)


@pytest.mark.parametrize("dynamic", [False, True], ids=["static", "dynamic"])
def test_a_module_over_the_cap_is_said_only_where_flit_reads_it(
    write: _Write,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    dynamic: bool,
) -> None:
    pytest.importorskip("flit_core")
    monkeypatch.setattr(_setup_cfg_directives, "MAX_LISTED_FILE_BYTES", _CAP)
    fields = (
        "dynamic = ['version', 'description']"
        if dynamic
        else "version = '3.0'\ndescription = 'x'"
    )
    requires, backend, _ = _LISTS["flit"]
    project = write(
        {
            "pyproject.toml": f"[build-system]\nrequires = ['{requires}']\n"
            f"build-backend = '{backend}'\n[project]\nname = 'demo'\n{fields}\n",
            "demo/__init__.py": '"""x"""\n__version__ = "9.0"\n' + _FILL,
        }
    )
    metadata, _, _ = read_project(project)
    assert metadata.version == (None if dynamic else "3.0")
    assert ("over-cap" in _codes(caplog)) is dynamic
