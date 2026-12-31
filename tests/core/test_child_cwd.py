# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""No program Pitloom starts takes code from the current directory."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from pitloom.assemble import generate_env_sbom
from pitloom.core import child_cwd, temp_dirs
from pitloom.core.child_cwd import child_environ, empty_dir, full_path
from pitloom.extract import env as env_module
from pitloom.extract.env_left_out import search_path
from tests._symlink import CAN_SYMLINK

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
    """The current directory above is one Python takes a module from; which
    of them first is the Python version's (3.10: ``runpy``)."""
    subprocess.run([sys.executable, "-m", "pipdeptree", "--json"], check=False)
    assert ran.exists()


def test_the_directory_is_empty_and_goes(tmp_path: Path) -> None:
    with empty_dir() as name:
        assert os.listdir(name) == []
        assert not os.path.samefile(name, tmp_path)
    assert not os.path.exists(name)


def test_a_directory_held_by_a_killed_program_is_waited_for(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Windows removes no directory that is one's current directory."""
    tries: list[bool] = []
    real = temp_dirs.rmtree

    def held(path: Path | str, *, ignore_errors: bool = False) -> None:
        tries.append(ignore_errors)
        if len(tries) > 2:
            real(path, ignore_errors=ignore_errors)

    monkeypatch.setattr(temp_dirs, "rmtree", held)
    with empty_dir() as name:
        pass
    assert tries == [True] * 3
    assert not os.path.exists(name)


def test_one_that_stays_held_is_left(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = iter([0.0, 1.0, 9.0])
    monkeypatch.setattr(child_cwd, "monotonic", lambda: next(clock))
    with monkeypatch.context() as held:
        held.setattr(temp_dirs, "rmtree", lambda *_args, **_kwargs: None)
        with empty_dir() as name:
            pass
    assert os.path.isdir(name)
    os.rmdir(name)


def test_without_a_temporary_directory_it_is_the_interpreters(
    ran: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(**_kwargs: object) -> str:
        raise FileNotFoundError("No usable temporary directory found")

    monkeypatch.setattr(tempfile, "mkdtemp", refuse)
    with empty_dir() as name:
        assert os.path.samefile(name, os.path.dirname(sys.executable))
    assert os.path.isdir(name)
    assert search_path(sys.executable)
    assert not ran.exists()


def test_a_relative_path_keeps_its_meaning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    here = os.getcwd()
    given = ["lib", "", ".", os.path.join(".", "x", ".."), os.path.join(here, "far")]
    for name in ("PATH", "PYTHONPATH"):
        monkeypatch.setenv(name, os.pathsep.join(given))
    relative = ("CONDA_PREFIX", "GIT_SSL_CAINFO", "PYTHONUSERBASE", "VIRTUAL_ENV")
    for name in relative:
        monkeypatch.setenv(name, "own")
    monkeypatch.setenv("SSL_CERT_FILE", "")
    monkeypatch.setenv("GIT_ASKPASS", "bare")
    monkeypatch.setenv("SSH_ASKPASS", os.path.join(".", "ask"))
    found = child_environ()
    kept = os.pathsep.join(os.path.join(here, one) for one in ("lib", "far"))
    assert (found["PATH"], found["PYTHONPATH"]) == (kept, kept)
    assert {found[name] for name in relative} == {os.path.join(here, "own")}
    assert found["SSL_CERT_FILE"] == "" and found["GIT_ASKPASS"] == "bare"
    assert found["SSH_ASKPASS"] == os.path.join(here, "ask")
    monkeypatch.setenv("PYTHONPATH", os.pathsep)
    assert "PYTHONPATH" not in child_environ()


def test_a_path_from_a_root_is_not_given_a_drive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """But for one spelt as Windows does, which is of the current one."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("HOME", "/c/Users/u")
    monkeypatch.setenv("VIRTUAL_ENV", "\\tools\\env")
    monkeypatch.setattr(os.path, "abspath", lambda path: f"C:{path}")
    found = child_environ()
    assert found["VIRTUAL_ENV"] == "C:\\tools\\env"
    assert (found["GIT_CONFIG_GLOBAL"], found["HOME"]) == ("/dev/null", "/c/Users/u")


def test_a_windows_device_stays_as_named(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "nul")
    monkeypatch.setenv("HOME", "own")
    full = {"nul": "\\\\.\\nul", "own": "C:\\own"}
    monkeypatch.setattr(os.path, "abspath", lambda path: full.get(path, path))
    found = child_environ()
    assert (found["GIT_CONFIG_GLOBAL"], found["HOME"]) == ("nul", "C:\\own")


@pytest.mark.parametrize("name", ["GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"])
def test_the_null_device_stays_as_named(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setenv(name, os.devnull)
    assert child_environ()[name] == os.devnull


def test_a_list_entry_that_comes_to_the_current_directory_goes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``C:`` does on Windows; here ``../here`` does."""
    (tmp_path / "here").mkdir()
    monkeypatch.chdir(tmp_path / "here")
    beside = os.path.join(os.pardir, "beside")
    given = [os.path.join(os.pardir, "here"), beside]
    if sys.platform == "win32":
        drive = os.path.splitdrive(os.getcwd())[0]
        given += [drive, f"{drive}.", drive.lower()]
    for name in ("PATH", "PYTHONPATH"):
        monkeypatch.setenv(name, os.pathsep.join(given))
    found = child_environ()
    assert {found[name] for name in ("PATH", "PYTHONPATH")} == {os.path.abspath(beside)}


@pytest.mark.skipif(not CAN_SYMLINK, reason="needs symlinks")
def test_a_link_to_the_current_directory_goes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "here").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "here", target_is_directory=True)
    monkeypatch.chdir(tmp_path / "here")
    monkeypatch.setenv("PATH", os.path.join(os.pardir, "link"))
    assert "PATH" not in child_environ()


def test_an_entry_that_holds_the_separator_goes_where_no_quotes_are_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Joined, it would be two other ones."""
    (tmp_path / f"a{os.pathsep}b").mkdir()
    monkeypatch.chdir(tmp_path / f"a{os.pathsep}b")
    far = str(tmp_path / "far")
    monkeypatch.setenv("PATH", os.pathsep.join(["lib", far]))
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(["lib", far]))
    assert child_environ(windows=False)["PATH"] == far
    found = child_environ(windows=True)
    lib = os.path.join(os.getcwd(), "lib")
    assert found["PATH"] == os.pathsep.join([f'"{lib}"', far])
    assert found["PYTHONPATH"] == far


@pytest.mark.parametrize(
    "windows",
    [
        True,
        pytest.param(
            False,
            marks=pytest.mark.skipif(sys.platform == "win32", reason="POSIX names"),
        ),
    ],
)
def test_windows_drops_the_quotes_and_the_last_spaces_of_an_entry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, windows: bool
) -> None:
    """The quotes of ``PATH`` alone: Python reads none in its own list."""
    monkeypatch.chdir(tmp_path)
    here = os.getcwd()
    plain, both = str(tmp_path / "a b"), str(tmp_path / f"c{os.pathsep}d")
    given = os.pathsep.join([f'"{plain}"', f'"{both}"', '"."', '""', " ", ". "])
    monkeypatch.setenv("PATH", given)
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join([plain, '"q"', " ", ". "]))
    found = child_environ(windows=windows)
    kept = [plain, os.path.join(here, '"q"')]
    if windows:
        assert found["PATH"] == os.pathsep.join([plain, f'"{both}"'])
    else:
        assert found["PATH"].startswith(os.path.join(here, f'"{plain}"'))
        kept += [os.path.join(here, " "), os.path.join(here, ". ")]
    assert found["PYTHONPATH"] == os.pathsep.join(kept)


def test_a_package_on_a_relative_path_is_still_listed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    metadata = tmp_path / "lib" / "probe_pkg-1.0.dist-info" / "METADATA"
    metadata.parent.mkdir(parents=True)
    metadata.write_bytes(b"Metadata-Version: 2.1\nName: probe-pkg\nVersion: 1.0\n")
    given = os.environ.get("PYTHONPATH")
    monkeypatch.setenv("PYTHONPATH", "lib" + (os.pathsep + given if given else ""))
    monkeypatch.chdir(tmp_path)
    assert os.path.join(os.getcwd(), "lib") in (found := search_path(sys.executable))
    assert all(found)
    assert "probe-pkg" in generate_env_sbom(offline=True)


def test_a_directory_named_in_full_is_the_users_choice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its packages are listed from any other directory."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PYTHONPATH", os.getcwd())
    assert child_environ()["PYTHONPATH"] == os.getcwd()
    assert os.getcwd() in search_path(sys.executable)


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

    monkeypatch.setattr(env_module, "run_timed", run)
    found = env_module.read_environment().python
    assert os.path.isabs(found) and os.path.samefile(found, python)


@pytest.mark.skipif(
    not CAN_SYMLINK or os.name == "nt",
    reason="a '..' after a link means its target's parent on POSIX only",
)
@pytest.mark.parametrize(
    ("given", "found"),
    [
        ("link/../ov/bin/python", "deep/ov/bin/python"),
        ("link/..", "deep"),
        ("link/../..b/c", "deep/..b/c"),
        ("..b/c", "work/..b/c"),
        ("link/x", "work/link/x"),
        ("./x", "work/x"),
    ],
)
@pytest.mark.parametrize("absolute", [False, True])
def test_a_parent_after_a_link_is_the_one_of_its_target(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    given: str,
    found: str,
    absolute: bool,
) -> None:
    root = Path(os.path.realpath(tmp_path))
    (root / "deep" / "real").mkdir(parents=True)
    (root / "work").mkdir()
    (root / "work" / "link").symlink_to(root / "deep" / "real")
    monkeypatch.chdir(root / "work")
    path = f"{root}/work/{given}" if absolute else given
    assert full_path(path) == f"{root}/{found}"
    monkeypatch.setenv("VIRTUAL_ENV", path)
    monkeypatch.setenv("PATH", path)
    if ".." in given.split("/") or not absolute:
        assert child_environ()["VIRTUAL_ENV"] == f"{root}/{found}"
        assert child_environ()["PATH"] == f"{root}/{found}"
    else:
        assert child_environ()["VIRTUAL_ENV"] == path


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps a current directory")
@pytest.mark.parametrize("variable", ["PATH", "PYTHONPATH"])
@pytest.mark.parametrize("entry", ["", ".", "./", "a/.."])
def test_the_current_directory_that_is_gone_is_dropped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, variable: str, entry: str
) -> None:
    gone = tmp_path / "gone"
    gone.mkdir()
    monkeypatch.chdir(gone)
    gone.rmdir()
    monkeypatch.setenv(variable, os.pathsep.join([entry, str(tmp_path)]))
    assert child_environ()[variable] == str(tmp_path)
