# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Pitloom imports no module from the directory it is started in."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import pitloom
from pitloom import _module_run

pytestmark = pytest.mark.platform

_SRC = str(Path(pitloom.__file__).resolve().parents[1])
#: What the console script does.
_SCRIPT = "import sys\nfrom pitloom.__main__ import main\nsys.exit(main())\n"


@pytest.fixture(name="project")
def _project(tmp_path: Path) -> Path:
    """Its ``json.py`` writes ``RAN`` beside it when it is imported."""
    folder = (tmp_path / "project").resolve()
    folder.mkdir()
    (folder / "json.py").write_bytes(b"open('RAN', 'w').close()\n")
    return folder


def _ran(project: Path, *argv: str, path: str = _SRC) -> bool:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONSAFEPATH"}
    subprocess.run(  # nosec B603
        [sys.executable, *argv],
        cwd=project,
        env={**env, "PYTHONPATH": path},
        capture_output=True,
        check=False,
        timeout=300,
    )
    return (project / "RAN").exists()


@pytest.mark.parametrize(
    "argv",
    [("-m", "pitloom"), ("-Bmpitloom",), ("-W", "ignore", "-m", "pitloom.__main__")],
    ids=["apart", "one-word", "after-options"],
)
@pytest.mark.parametrize("empty", [False, True], ids=["path", "empty-entry"])
def test_a_module_beside_it_is_not_imported(
    project: Path, argv: tuple[str, ...], empty: bool
) -> None:
    path = _SRC + os.pathsep if empty else _SRC
    assert not _ran(project, *argv, "--version", path=path)


@pytest.mark.parametrize("name", ["loom", "pitloom.exe"])
def test_a_console_script_drops_an_empty_entry(
    tmp_path: Path, project: Path, name: str
) -> None:
    """First on the import path but for the script's own directory."""
    script = tmp_path / name
    script.write_text(_SCRIPT, encoding="utf-8")
    path = os.pathsep + _SRC
    assert not _ran(project, str(script), "--version", path=path)
    other = script.with_name("another")
    script.rename(other)
    assert _ran(project, str(other), "--version", path=path)


def test_another_program_keeps_its_import_path(project: Path) -> None:
    """One that ``-m`` runs and that imports Pitloom."""
    (project / "tool.py").write_bytes(b"import pitloom\n")
    assert _ran(project, "-m", "tool")


@pytest.mark.parametrize(
    ("argv", "options", "flags", "entries", "kept"),
    [
        ("-m", ["-m", "pitloom"], {}, None, 1),
        ("-m", ["-m", "pitloom"], {"safe_path": True}, None, 2),
        ("-m", ["-m", "pitloom"], {"isolated": 1}, None, 2),
        ("-m", ["-m", "pitloom"], {}, [""], 1),
        ("-m", ["-m", "pitloom"], {}, ["", "/lib"], 0),
        ("-m", ["-m", "pitloom"], {"ignore_environment": 1}, ["", "/lib"], 1),
        ("-m", ["-m", "pitloom"], {}, ["", "HERE"], 1),
        ("-m", ["--check-hash-based-pycs", "never", "-m", "other"], {}, ["."], 2),
        ("-m", ["-Xm", "-Wm", "-m"], {}, ["."], 2),
        ("-m", ["-Xim", "pitloom"], {}, ["."], 2),
        ("-m", ["-Wim", "pitloom"], {}, ["."], 2),
        ("-m", [], {}, ["."], 2),
        ("/bin/loom", [], {}, ["."], 0),
        ("/bin/loom", [], {}, None, 2),
        ("/bin/loom", [], {}, ["HERE"], 2),
        ("/bin/loomed", [], {}, ["."], 2),
        (None, [], {}, ["."], 2),
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_the_current_directory_goes_from_where_python_put_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    argv: str | None,
    options: list[str],
    flags: dict[str, object],
    entries: list[str] | None,
    kept: int,
) -> None:
    """*kept*: how many of the two entries that name it stay."""
    monkeypatch.chdir(tmp_path)
    here = os.getcwd()
    away = os.path.join(here, "away")
    fake = SimpleNamespace(
        argv=[] if argv is None else [argv],
        orig_argv=["python", *options],
        flags=SimpleNamespace(**{"isolated": 0, "ignore_environment": 0, **flags}),
        path=[here, away, here],
    )
    monkeypatch.setattr(_module_run, "sys", fake)
    monkeypatch.delenv("PYTHONPATH", raising=False)
    if entries is not None:
        given = os.pathsep.join(here if one == "HERE" else one for one in entries)
        monkeypatch.setenv("PYTHONPATH", given)
    _module_run.leave_current_directory()
    assert fake.path.count(here) == kept
    assert away in fake.path


def test_an_entry_python_left_empty_goes_too(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["loom"])
    monkeypatch.setattr(sys, "path", ["/lib", "", "."])
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(["/lib", ""]))
    _module_run.leave_current_directory()
    assert sys.path == ["/lib"]


def test_one_that_is_not_first_was_not_put_there(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    given = ["/lib", os.getcwd()]
    monkeypatch.setattr(sys, "argv", ["-m"])
    monkeypatch.setattr(sys, "orig_argv", ["python", "-m", "pitloom"])
    monkeypatch.setattr(sys, "path", list(given))
    monkeypatch.delenv("PYTHONPATH", raising=False)
    _module_run.leave_current_directory()
    assert sys.path == given


def test_a_current_directory_that_is_gone_is_left(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def gone() -> str:
        raise FileNotFoundError

    before = list(sys.path)
    monkeypatch.setattr(sys, "argv", ["loom"])
    monkeypatch.setattr(os, "getcwd", gone)
    _module_run.leave_current_directory()
    assert sys.path == before


@pytest.mark.parametrize(
    ("program", "given", "kept"),
    [
        ("loom", ["", "/bin", "", "."], ["/bin", "."]),
        ("loom", ["/bin"], ["/bin"]),
        ("loom", [""], None),
        ("loom", None, None),
        ("another", ["", "/bin"], ["", "/bin"]),
    ],
    ids=["empty", "none-empty", "all-empty", "unset", "another-program"],
)
def test_an_empty_entry_of_path_is_dropped(
    monkeypatch: pytest.MonkeyPatch,
    program: str,
    given: list[str] | None,
    kept: list[str] | None,
) -> None:
    """It means the current directory, whose ``uname`` a library would start."""
    monkeypatch.setattr(sys, "argv", [program])
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.delenv("PYTHONPATH", raising=False)
    monkeypatch.delenv("PATH")
    if given is not None:
        monkeypatch.setenv("PATH", os.pathsep.join(given))
    _module_run.leave_current_directory()
    assert os.environ.get("PATH") == (None if kept is None else os.pathsep.join(kept))
