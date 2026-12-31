# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency whose requirement is over a cap keeps its name in the SBOM,
with no version, wherever the project states it, and is said once.

See also: tests/extract/project/test_setup_cfg_requirements_files.py (the
listed files), tests/core/test_pep508.py (the caps).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from pitloom.core.clone_mark import reading_remote_clone
from pitloom.extract.project import _requirements_files, read_project
from pitloom.extract.project._requirements_files import (
    pep508_only,
    requirements_and_options,
    setup_cfg_requirement_lines,
)
from tests._linear_time import assert_linear_time
from tests._wheel_fixtures import run_cli

_DIGITS = "a==1." + "1" * 700
_NESTED = "a; " + "(" * 80 + "python_version > '3'" + ")" * 80
_NAMED = '[project]\nname = "x"\nversion = "1"\n'
_CFG = "[metadata]\nname = x\nversion = 1\n[options]\ninstall_requires ="
_FILES = {
    "project": lambda text: {
        "pyproject.toml": f"{_NAMED}dependencies = {json.dumps([text, 'b'])}\n"
    },
    "setup.cfg": lambda text: {"setup.cfg": f"{_CFG}\n  {text}\n  b\n"},
    "setup.cfg-file": lambda text: {
        "setup.cfg": f"{_CFG} file: r.txt\n",
        "r.txt": f"{text}\nb\n",
    },
    "setup.py": lambda text: {
        "setup.py": "from setuptools import setup\n"
        f"setup(name='x', version='1', install_requires=[{text!r}, 'b'])\n"
    },
    "dynamic": lambda text: {
        "pyproject.toml": f'{_NAMED}dynamic = ["dependencies"]\n'
        "[build-system]\nrequires = ['setuptools']\n"
        "build-backend = 'setuptools.build_meta'\n"
        "[tool.setuptools.dynamic]\ndependencies = {file = 'r.txt'}\n",
        "r.txt": f"{text}\nb\n",
    },
}


@pytest.mark.parametrize("text", [_DIGITS, _NESTED], ids=["digits", "nesting"])
@pytest.mark.parametrize("source", _FILES)
def test_a_dependency_over_a_cap_keeps_its_name(
    source: str,
    text: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / "p"
    root.mkdir()
    for name, content in _FILES[source](text).items():
        (root / name).write_text(content, encoding="utf-8")
    out = tmp_path / "o.json"

    run = run_cli(monkeypatch, capsys, "project", root, "-o", out, "--offline")

    assert run.status == 0
    assert run.codes.count("over-cap") == 1
    assert "requirement-invalid" not in run.codes
    packages = {
        one["name"]: one.get("software_packageVersion")
        for one in json.loads(out.read_text(encoding="utf-8"))["@graph"]
        if one["type"] == "software_Package"
    }
    assert packages == {"x": "1", "a": None, "b": None}


_LONG = "1" * 700
_DEEP = "(" * 80 + "os_name == 'x'" + ")" * 80


@pytest.mark.parametrize(
    ("value", "kept"),
    [
        # a marker over a cap stays with its requirement, never a package
        (f"a==2; python_version < '3.{_LONG}'; b", 2),
        (f"a==2;python_version<'3.{_LONG}'", 1),
        (f"a; {_DEEP}; b", 2),
        (f"a==1.{_LONG}; os_name == 'x'; b", 2),
        # a requirement over a cap is its own
        (f"a; b==1.{_LONG}", 2),
        (f"a; b[c, d] (>= 1.{_LONG}); c", 3),
        (f"a; b @ https://h/{_LONG}.whl", 2),
    ],
    ids=["marker", "tight", "nested", "then-marker", "version", "extras", "url"],
)
def test_a_one_line_value_splits_as_one_under_the_caps(value: str, kept: int) -> None:
    short = value.replace(_LONG, "1").replace(_DEEP, "os_name == 'x'")
    lines = setup_cfg_requirement_lines(value)
    under = [one.replace(" ", "") for one in setup_cfg_requirement_lines(short)]
    assert [
        one.replace(_LONG, "1").replace(_DEEP, "os_name == 'x'").replace(" ", "")
        for one in lines
    ] == under
    assert len(pep508_only(lines, "f", quiet=True)) == kept


@pytest.mark.parametrize(
    "text",
    [f"!!! 1<{_LONG}", f"a b {_LONG}", f'"a==1.{_LONG}"', f"a == '1.{_LONG}'"],
    ids=["marks", "words", "quoted", "marker"],
)
def test_text_over_a_cap_that_names_no_package_is_left_out(text: str) -> None:
    assert pep508_only([text, "b"], "f", quiet=True) == ["b"]


def _parts(first: str, part: str) -> Callable[[int], str]:
    """A one-line value of about a length: *first*, then *part* repeated."""
    return lambda size: first + part * (size // len(part))


_OVER = f"a==1.{_LONG}"


@pytest.mark.parametrize(
    "make",
    [
        _parts(_OVER, ";x y0"),
        _parts(_OVER, ";python_version<'4' and "),
        _parts("a", f";python_version<'3.{_LONG}'"),
        _parts("", f"{_OVER};x y0;"),
        _parts("a @ https://h/x", ";="),
        _parts("a @ https://h/x", ";"),
    ],
    ids=["words", "markers", "over-cap-markers", "over-cap-items", "url", "empty"],
)
def test_a_one_line_value_is_split_in_linear_time(make: Callable[[int], str]) -> None:
    assert_linear_time(setup_cfg_requirement_lines, make, short=8_000)


@pytest.mark.parametrize("run", ["a.", "a ", " ", "a[", "a[]", "(", "=", "a("])
def test_a_long_run_of_one_shape_is_told_in_linear_time(run: str) -> None:
    make = _parts("a", run)
    assert_linear_time(
        lambda text: pep508_only([text], "f", quiet=True),
        lambda size: f"{make(size)}! {_LONG}",
        short=8_000,
    )


def test_a_clones_listed_lines_are_told_in_linear_time() -> None:
    make = _parts("", f"{_OVER}; x y0\n")

    def told(text: str) -> None:
        for line in requirements_and_options(text)[0]:
            _requirements_files._is_kept(line)  # pylint: disable=protected-access

    assert_linear_time(told, make, short=8_000)


def test_an_item_takes_its_marker_and_the_semicolons_of_its_url() -> None:
    assert _requirements_files._MAX_ITEM_PARTS == 16  # pylint: disable=protected-access
    url = "a @ https://h/x" + ";=" * 15
    value = f'{url} ; os_name == "x"; b'
    assert setup_cfg_requirement_lines(value) == [f'{url} ; os_name == "x"', "b"]
    value = "a @ https://h/x" + ";=" * 17 + "; b"
    assert setup_cfg_requirement_lines(value) == [
        "a @ https://h/x" + ";=" * 16,
        "=",
        "b",
    ]


def test_an_item_after_one_over_a_cap_takes_its_marker() -> None:
    value = f"{_OVER}; os_name=='x'; b; os_name=='y'; c"
    assert setup_cfg_requirement_lines(value) == [
        f"{_OVER}; os_name=='x'",
        "b; os_name=='y'",
        "c",
    ]


def test_an_item_over_a_cap_takes_one_marker_at_most() -> None:
    value = f"{_OVER}; b>=2; c"
    assert setup_cfg_requirement_lines(value) == [_OVER, "b>=2", "c"]
    value = f"{_OVER}; os_name == 'x' and ; os_name == 'y' and ; b>=2; c"
    lines = setup_cfg_requirement_lines(value)
    assert lines == [f"{_OVER}; os_name == 'x' and", "os_name == 'y' and", "b>=2", "c"]
    assert pep508_only(lines, "f", quiet=True) == [lines[0], "b>=2", "c"]


def test_a_listed_file_of_a_clone_keeps_the_name_too(tmp_path: Path) -> None:
    (tmp_path / "setup.cfg").write_text(f"{_CFG} file: r.txt\n", encoding="utf-8")
    (tmp_path / "r.txt").write_text(f"{_DIGITS}\nb\n", encoding="utf-8")
    with reading_remote_clone(str(tmp_path)):
        metadata = read_project(tmp_path)[0]
    assert metadata.dependencies == [_DIGITS, "b"]
