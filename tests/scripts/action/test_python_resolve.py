# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``scripts/action/python-resolve.sh`` against stub interpreters."""

import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from tests.scripts.action.conftest import StubBin

Source = Callable[..., "subprocess.CompletedProcess[str]"]

WORKING = 'case "$1" in -c) exit 0 ;; esac\n'
BROKEN = "exit 1\n"


@pytest.fixture(name="source")
def source_fixture(stub_bin: "StubBin", scripts_dir: Path) -> Source:
    """Return ``source(snippet, **env)``: run bash code after sourcing the script."""
    script = scripts_dir / "action" / "python-resolve.sh"

    def run(snippet: str, **env: str) -> "subprocess.CompletedProcess[str]":
        return stub_bin.run(
            ["-c", f'set -eu -o pipefail; . "{script}"; {snippet}'], **env
        )

    return run


@pytest.mark.parametrize(
    ("stubs", "expected"),
    [
        ({"python": WORKING, "python3": WORKING}, "python"),
        ({"python3": WORKING}, "python3"),
        ({"python": WORKING}, "python"),
        ({"python": BROKEN, "python3": WORKING}, "python3"),
        ({"python": BROKEN, "python3": BROKEN}, ""),
        ({}, ""),
    ],
    ids=[
        "prefers-python",
        "python3-only",
        "python-only",
        "skips-broken",
        "all-broken",
        "none",
    ],
)
def test_python_bin_resolution(
    stub_bin: "StubBin", source: Source, stubs: dict[str, str], expected: str
) -> None:
    for name, body in stubs.items():
        stub_bin.add(name, body)
    result = source('echo "[${python_bin}]"')
    assert result.returncode == 0
    assert result.stdout.strip() == f"[{expected}]"


def test_require_python_fails_with_an_annotation_when_none(source: Source) -> None:
    result = source("require_python; echo unreachable")
    assert result.returncode == 1
    assert "::error::" in result.stdout
    assert "unreachable" not in result.stdout


def test_require_python_passes_when_found(stub_bin: "StubBin", source: Source) -> None:
    stub_bin.add("python", WORKING)
    result = source("require_python; echo reached")
    assert result.returncode == 0
    assert "reached" in result.stdout


def test_python_text_drops_cr_and_forces_utf8(
    stub_bin: "StubBin", source: Source
) -> None:
    stub_bin.add(
        "python",
        WORKING + "printf 'a\\r\\n'; printf 'enc=%s\\r\\n' \"$PYTHONIOENCODING\"\n",
    )
    result = source("python_text script.py")
    assert result.returncode == 0
    assert result.stdout == "a\nenc=utf-8\n"


@pytest.mark.parametrize("pipefail", ["-o", "+o"])
def test_python_text_keeps_the_python_exit_status(
    stub_bin: "StubBin", source: Source, pipefail: str
) -> None:
    """Independent of the caller's ``pipefail`` setting."""
    stub_bin.add("python", WORKING + "printf 'partial\\n'; exit 3\n")
    result = source(f"set {pipefail} pipefail; python_text script.py || echo rc=$?")
    assert result.returncode == 0
    assert result.stdout.splitlines() == ["partial", "rc=3"]


def test_python_text_prints_nothing_for_empty_output(
    stub_bin: "StubBin", source: Source
) -> None:
    stub_bin.add("python", WORKING)
    result = source("python_text script.py")
    assert result.returncode == 0
    assert result.stdout == ""


def test_python_text_without_python_fails(source: Source) -> None:
    result = source("python_text script.py")
    assert result.returncode == 127
    assert result.stdout == ""
    assert result.stderr != ""


#: Modules the scripts' own code imports, first or in turn.
PLANTED = ("glob", "json", "os", "pip", "runpy", "shlex", "sitecustomize", "zipfile")


@pytest.fixture(name="project")
def _project(stub_bin: "StubBin", tmp_path: Path) -> Path:
    """The checked-out project a step runs in, holding files named as modules
    Python imports, and the real interpreter."""
    project = tmp_path / "project"
    project.mkdir()
    for name in PLANTED:
        (project / f"{name}.py").write_text(
            f"open({str(tmp_path / 'ran')!r}, 'a').write({name!r})\n",
            encoding="utf-8",
        )
    stub_bin.add("python", f'exec "{sys.executable}" "$@"\n')
    stub_bin.cwd = project
    return project


@pytest.mark.parametrize("path", ["", ":", ".:/nowhere", "/nowhere:"])
def test_no_module_of_the_project_is_run(
    source: Source, project: Path, path: str
) -> None:
    code = "import glob, shlex, zipfile, sys; print(len(glob.glob(sys.argv[1])))"
    result = source(
        f"python_code '{code}' '*.py'; python_module pip --version", PYTHONPATH=path
    )
    assert result.returncode == 0, result.stderr
    first, second = result.stdout.splitlines()
    assert first == str(len(PLANTED))  # the project is still where it looks
    assert second.startswith("pip ")
    assert not (project.parent / "ran").exists()


def test_a_planted_module_would_run(source: Source, project: Path) -> None:
    """The project above is one Python takes a module from."""
    source('"${python_bin}" -c "import shlex"')
    assert (project.parent / "ran").read_text(encoding="utf-8") == "shlex"


@pytest.mark.parametrize(
    ("given", "sep", "kept"),
    [
        ("/a:b::.:./:./.:sub/..:/c", ":", "/a:b:/c"),
        ("", ":", ""),
        (r"C:\a;;.;D:\b", ";", r"C:\a;D:\b"),
        (";", ";", ""),
    ],
)
def test_the_current_directory_leaves_a_list(
    stub_bin: "StubBin", source: Source, tmp_path: Path, given: str, sep: str, kept: str
) -> None:
    (tmp_path / "sub").mkdir()
    stub_bin.cwd = tmp_path
    assert source(f"without_current_dir '{given}' '{sep}'").stdout == kept


def test_a_workspace_named_in_full_stays(
    stub_bin: "StubBin", source: Source, tmp_path: Path
) -> None:
    stub_bin.cwd = tmp_path
    result = source("printf '%s' \"${PYTHONPATH}\"", PYTHONPATH=f"{tmp_path}:")
    assert result.stdout == str(tmp_path)


@pytest.mark.parametrize("ostype", ["msys", "cygwin"])
def test_pythonpath_of_a_windows_shell_has_semicolons(
    source: Source, scripts_dir: Path, ostype: str
) -> None:
    script = scripts_dir / "action" / "python-resolve.sh"
    snippet = (
        f"OSTYPE={ostype}; PYTHONPATH=';C:/a;.'; . '{script}'; "
        "printf '%s' \"${PYTHONPATH}\""
    )
    assert source(snippet).stdout == "C:/a"


def test_a_python_of_the_project_is_not_run(
    source: Source, project: Path, stub_bin: "StubBin"
) -> None:
    planted = project / "python"
    planted.write_text(f"#!{stub_bin.bash}\necho ran > '{project.parent}/ran'\n")
    planted.chmod(0o755)
    result = source("python_text -V", PATH=f":{stub_bin.directory}")
    assert result.stdout.startswith("Python 3")
    assert not (project.parent / "ran").exists()


def test_python_code_is_in_utf8_whatever_the_locale(
    source: Source, project: Path
) -> None:
    assert project.is_dir()
    result = source(
        "python_code 'import sys; print(sys.flags.utf8_mode)'", LC_ALL="C.UTF-8"
    )
    assert result.stdout == "1\n"


def test_the_action_starts_python_through_these_functions_only(
    scripts_dir: Path,
) -> None:
    """One started by hand would take modules from the project."""
    files = [scripts_dir.parent / "action.yml", *(scripts_dir / "action").glob("*.sh")]
    by_hand = re.compile(r'"\$\{python_bin\}" +-|python_text +-|python3? +-[cm]')
    found = {
        f"{file.name}: {line.strip()}"
        for file in files
        for line in file.read_text(encoding="utf-8").splitlines()
        if by_hand.search(line) and not line.lstrip().startswith("#")
    }
    assert {one.partition(":")[0] for one in found} == {"python-resolve.sh"}, found
