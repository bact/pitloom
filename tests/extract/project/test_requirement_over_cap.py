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
import time
from pathlib import Path

import pytest

from pitloom.core.clone_mark import reading_remote_clone
from pitloom.extract.project import read_project
from pitloom.extract.project._requirements_files import (
    pep508_only,
    setup_cfg_requirement_lines,
)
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


@pytest.mark.parametrize("run", ["a.", "a ", " ", "a[", "a[]", "(", "=", "a("])
def test_a_long_run_of_one_shape_is_told_in_linear_time(run: str) -> None:
    text = f"a{run * 20_000}! {_LONG}"
    start = time.monotonic()
    pep508_only([text], "f", quiet=True)
    assert time.monotonic() - start < 5


def test_a_listed_file_of_a_clone_keeps_the_name_too(tmp_path: Path) -> None:
    (tmp_path / "setup.cfg").write_text(f"{_CFG} file: r.txt\n", encoding="utf-8")
    (tmp_path / "r.txt").write_text(f"{_DIGITS}\nb\n", encoding="utf-8")
    with reading_remote_clone(str(tmp_path)):
        metadata = read_project(tmp_path)[0]
    assert metadata.dependencies == [_DIGITS, "b"]
