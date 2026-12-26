# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""No program Pitloom starts takes code from the current directory."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from pitloom.assemble import generate_env_sbom
from pitloom.core.child_cwd import empty_dir, python_environ
from pitloom.extract import env as env_module
from pitloom.extract.env_left_out import search_path

pytestmark = pytest.mark.platform

#: Modules an interpreter, ``pipdeptree`` or its question imports.
_PLANTED = ("json", "os", "pipdeptree", "runpy", "sitecustomize", "tempfile")


@pytest.fixture(name="ran")
def _ran(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The current directory holds modules that write this file when run."""
    ran = tmp_path / "ran"
    project = tmp_path / "project"
    project.mkdir()
    for name in _PLANTED:
        code = f"open({str(ran)!r}, 'a', encoding='utf-8').write({name!r})\n"
        (project / f"{name}.py").write_bytes(code.encode())
    monkeypatch.chdir(project)
    monkeypatch.delenv("PYTHONSAFEPATH", raising=False)
    return ran


@pytest.mark.parametrize("path", [None, os.pathsep, "."], ids=["none", "empty", "dot"])
def test_an_environment_is_read_without_running_a_file_beside_it(
    ran: Path, monkeypatch: pytest.MonkeyPatch, path: str | None
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    given = os.environ.get("PYTHONPATH")
    if path is not None:
        both = path if given is None else given + os.pathsep + path
        monkeypatch.setenv("PYTHONPATH", both)
    planted = generate_env_sbom(offline=True)
    assert not ran.exists()
    monkeypatch.chdir(ran.parent)
    assert generate_env_sbom(offline=True) == planted


@pytest.mark.parametrize("path", [None, os.pathsep], ids=["none", "empty"])
def test_an_interpreter_is_asked_without_running_a_file_beside_it(
    ran: Path, monkeypatch: pytest.MonkeyPatch, path: str | None
) -> None:
    if path is not None:
        monkeypatch.setenv("PYTHONPATH", path)
    assert search_path(sys.executable)
    assert not ran.exists()


def test_a_planted_file_would_run(ran: Path) -> None:
    """The current directory above is one Python takes a module from."""
    subprocess.run([sys.executable, "-m", "pipdeptree", "--json"], check=False)
    assert "pipdeptree" in ran.read_text(encoding="utf-8")


def test_the_directory_is_empty_and_goes(tmp_path: Path) -> None:
    with empty_dir() as name:
        assert os.listdir(name) == []
        assert not os.path.samefile(name, tmp_path)
    assert not os.path.exists(name)


def test_a_relative_path_keeps_its_meaning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    here = os.getcwd()
    given = ["lib", "", ".", here, os.path.join(here, "x", "..", "far")]
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(given))
    monkeypatch.setenv("VIRTUAL_ENV", "venv")
    monkeypatch.setenv("CONDA_PREFIX", "")
    found = python_environ()
    assert found["PYTHONPATH"] == os.pathsep.join(
        os.path.join(here, one) for one in ("lib", "far")
    )
    assert found["VIRTUAL_ENV"] == os.path.join(here, "venv")
    assert found["CONDA_PREFIX"] == ""
    monkeypatch.setenv("PYTHONPATH", os.pathsep)
    assert "PYTHONPATH" not in python_environ()


def test_a_relative_active_environment_is_named_in_full(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    python = tmp_path / "venv" / env_module.INTERPRETERS[0]
    python.parent.mkdir(parents=True)
    python.write_bytes(b"")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("VIRTUAL_ENV", "venv")

    def run(argv: list[str], **_: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(argv, 0, b"[]", b"")

    monkeypatch.setattr(subprocess, "run", run)
    found = env_module.read_environment().python
    assert os.path.isabs(found) and os.path.samefile(found, python)
