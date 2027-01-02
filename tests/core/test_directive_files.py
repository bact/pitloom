# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The files that a ``setup.cfg`` or a ``pyproject.toml`` has its values read
from are not read by setuptools, nor joined, when they are over a cap together.

See also: tests/extract/project/test_project_file_over_cap.py (the two files).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import _models_wheel_dispatch as dispatch
from pitloom.core import directive_files
from pitloom.core.directive_files import cfg_files, pyproject_files, refuse_large
from pitloom.core.discovery_limit import FileListNotReadError
from pitloom.extract.project import _setup_cfg_directives
from pitloom.extract.project.setuptools import read_setuptools
from tests._code_records import coded

pytestmark = pytest.mark.platform

# pylint: disable-next=protected-access
_discover_included_files = dispatch._discover_included_files
log = logging.getLogger("pitloom.test")
_LIMIT = 1_000
_CFG = "[metadata]\nname = demo\nversion = 1.0\nlong_description = file: {}\n"
_TOML = (
    '[build-system]\nrequires = ["setuptools"]\n'
    'build-backend = "setuptools.build_meta"\n'
    '[project]\nname = "demo"\nversion = "1.0"\ndynamic = ["readme"]\n'
    "[tool.setuptools.dynamic]\nreadme = {{file = [{}]}}\n"
)


@pytest.fixture(autouse=True)
def _small_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    for module in (directive_files, _setup_cfg_directives):
        monkeypatch.setattr(module, "DIRECTIVE_FILES_BYTES", _LIMIT)


def _project(folder: Path, times: int, *, toml: bool) -> Path:
    """A project that names a file of 400 bytes *times* times."""
    (folder / "TEXT").write_bytes(b"x" * 400)
    (folder / "demo").mkdir()
    (folder / "demo" / "__init__.py").write_bytes(b"")
    name, content = ("pyproject.toml", _TOML) if toml else ("setup.cfg", _CFG)
    named = ", ".join(['"TEXT"' if toml else "TEXT"] * times)
    (folder / name).write_text(content.format(named), encoding="utf-8")
    return folder / name


@pytest.mark.parametrize("toml", [False, True], ids=["setup.cfg", "pyproject"])
@pytest.mark.parametrize("times", [2, 3], ids=["in", "over"])
def test_no_file_list_is_read_past_the_cap(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, times: int, toml: bool
) -> None:
    config = _project(tmp_path, times, toml=toml)
    if times == 2:
        files, _ = _discover_included_files(tmp_path)
        assert "demo/__init__.py" in {one.distribution_path for one in files}
        assert not coded(caplog)
        return
    with pytest.raises(FileListNotReadError, match="byte limit 1000"):
        _discover_included_files(tmp_path)
    ((code, message),) = coded(caplog)
    assert code == "over-cap"
    assert message == (
        f"FILE={config}: larger than the {_LIMIT}-byte file-directive-total cap; "
        "file list not read"
    )


@pytest.mark.parametrize("times", [2, 3], ids=["in", "over"])
def test_the_texts_of_a_setup_cfg_value_are_joined_up_to_the_cap(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, times: int
) -> None:
    _project(tmp_path, times, toml=False)
    readme = read_setuptools(tmp_path)[0].readme
    assert readme == ("\n".join(["x" * 400] * 2) if times == 2 else None)
    said = [message for _, message in coded(caplog)]
    line = (
        f"FILE=TEXT: larger than the {_LIMIT}-character file-directive-total cap; "
        "skipped for setup.cfg metadata.long_description"
    )
    assert said == ([] if times == 2 else [line])


def test_texts_of_exactly_the_cap_are_joined(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_setup_cfg_directives, "DIRECTIVE_FILES_BYTES", 800)
    _project(tmp_path, 2, toml=False)
    assert read_setuptools(tmp_path)[0].readme == "\n".join(["x" * 400] * 2)
    assert not coded(caplog)


@pytest.mark.parametrize(
    ("named", "opened"),
    [("TEXT, TEXT, B", ["TEXT", "B"]), ("TEXT, TEXT, TEXT, B", ["TEXT"])],
    ids=["once", "none-past-the-cap"],
)
def test_a_file_named_again_is_read_once_and_none_past_the_cap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, named: str, opened: list[str]
) -> None:
    _project(tmp_path, 1, toml=False)
    (tmp_path / "B").write_bytes(b"b")
    (tmp_path / "setup.cfg").write_text(_CFG.format(named), encoding="utf-8")
    read: list[str] = []
    real = _setup_cfg_directives.read_listed_file

    def spy(folder: Path, name: str, what: str) -> tuple[bool, str | None]:
        if what.endswith("long_description"):
            read.append(name)
        return real(folder, name, what)

    monkeypatch.setattr(_setup_cfg_directives, "read_listed_file", spy)
    read_setuptools(tmp_path)
    assert read == opened


@pytest.mark.parametrize(
    ("value", "files"),
    [
        ("file: a, b,\n c", ["a", "b", "c"]),
        ("file:a", ["a"]),
        ("a file: b", []),
        ("", []),
    ],
)
def test_the_files_of_a_setup_cfg_value(value: str, files: list[str]) -> None:
    assert cfg_files(value) == files


@pytest.mark.parametrize(
    ("data", "files"),
    [
        ({}, []),
        ({"project": {"readme": "R"}}, ["R"]),
        ({"project": {"readme": {"file": "R"}, "license": {"file": "L"}}}, ["R", "L"]),
        ({"project": {"readme": {"text": "x"}, "license": "MIT"}}, []),
        ({"project": [], "tool": {"setuptools": 1}}, []),
        ({"project": {"readme": {"file": True}}}, []),
        ({"project": {"readme": {"file": 7}}}, []),
        (
            {
                "tool": {
                    "setuptools": {
                        "dynamic": {
                            "version": {"attr": "a.b"},
                            "dependencies": {"file": ["a", "a", 1]},
                            "optional-dependencies": {"x": {"file": "b"}},
                        }
                    }
                }
            },
            ["a", "a", "b"],
        ),
    ],
    ids=["none", "readme", "tables", "text", "malformed", "true", "number", "dynamic"],
)
def test_the_files_of_a_pyproject(data: dict[str, Any], files: list[str]) -> None:
    assert list(pyproject_files(data)) == files


@pytest.mark.parametrize(
    "make",
    [lambda path: None, lambda path: path.mkdir()],
    ids=["missing", "folder"],
)
def test_what_setuptools_passes_over_has_no_size(
    tmp_path: Path, make: Callable[[Path], None], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(directive_files, "DIRECTIVE_FILES_BYTES", 0)
    make(tmp_path / "a")
    refuse_large(log, tmp_path / "setup.cfg", ["a", "a\0b"])
    (tmp_path / "b").write_bytes(b"x")
    with pytest.raises(FileListNotReadError):
        refuse_large(log, tmp_path / "setup.cfg", ["b"])
