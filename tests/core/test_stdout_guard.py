# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``--allow-build -o -``: the standard output is the SBOM alone, whatever the
project's code prints, in each process that runs it.

Each test asks a real process, as descriptor 1 is what a program inherits.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.platform

#: Prints in each way that code can: by Python, by the descriptor and by a
#: program it starts.
_PRINTS = (
    "import os, subprocess, sys\n"
    "print('by python')\n"
    "os.write(1, b'by descriptor\\n')\n"
    "subprocess.run([sys.executable, '-c', 'print(\"by program\")'], check=True)\n"
)
_HOW = ("by python", "by descriptor", "by program")

_BUILD = (
    '[build-system]\nrequires = []\nbuild-backend = "{}"\n[project]\nname = "pkg"\n'
)
#: ``pyproject.toml``, the file of the project's code, and what follows the prints.
_PROJECTS = {
    "setuptools": (
        _BUILD.format("setuptools.build_meta")
        + 'version = "1"\n[tool.setuptools]\npackages = ["pkg"]\n'
        '[tool.setuptools.cmdclass]\nbuild_py = "own.Build"\n',
        "own.py",
        "from setuptools.command.build_py import build_py\n"
        "class Build(build_py):\n    pass\n",
    ),
    "hatchling": (
        _BUILD.format("hatchling.build")
        + 'version = "1"\n[tool.hatch.metadata.hooks.custom]\n',
        "hatch_build.py",
        "from hatchling.metadata.plugin.interface import MetadataHookInterface\n"
        "class Hook(MetadataHookInterface):\n"
        "    def update(self, metadata):\n        pass\n",
    ),
    "pdm": (
        _BUILD.format("pdm.backend")
        + 'version = "1"\n[tool.pdm.build]\ncustom-hook = "own.py"\n',
        "own.py",
        "def pdm_build_initialize(context):\n    pass\n",
    ),
    "pdm-version": (
        _BUILD.format("pdm.backend")
        + 'dynamic = ["version"]\n[tool.pdm.version]\nsource = "file"\n'
        'path = "pkg/__init__.py"\n[tool.pdm.build]\ncustom-hook = "own.py"\n',
        "own.py",
        "",
    ),
}
#: The command line, which starts no process of its own if ``frozen``.
_LOOM = (
    "import sys\n"
    "if sys.argv.pop(1) == 'here':\n    sys.frozen = True\n"
    "from pitloom.__main__ import main\n"
    "sys.exit(main())\n"
)


def _run(*args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, *args], capture_output=True, check=False, timeout=120
    )


@pytest.mark.parametrize("where", ["own", "here"])
@pytest.mark.parametrize("kind", _PROJECTS)
def test_the_sbom_is_alone_on_stdout(tmp_path: Path, kind: str, where: str) -> None:
    table, name, rest = _PROJECTS[kind]
    (tmp_path / "pyproject.toml").write_text(table, encoding="utf-8")
    (tmp_path / name).write_text(_PRINTS + rest, encoding="utf-8")
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg/__init__.py").write_bytes(b"__version__ = '3'\n")
    command = ["project", str(tmp_path), "--allow-build", "--offline", "-o", "-"]
    done = _run("-c", _LOOM, where, *command)
    err = done.stderr.decode()
    assert done.returncode == 0, err
    assert json.loads(done.stdout)["@graph"]
    assert all(how in err for how in _HOW), err
    assert ("no process to match its patterns" in err) is (where == "here")


#: Prints after the SBOM, if it runs in the process that writes it.
_LATE = {
    "exit-handler": "import atexit\natexit.register(print, 'late')\n",
    "thread": (
        "import threading, time\n"
        "def late():\n    time.sleep(2)\n    print('late', flush=True)\n"
        "threading.Thread(target=late).start()\n"
    ),
}


@pytest.mark.parametrize("late", _LATE)
@pytest.mark.parametrize("kind", _PROJECTS)
def test_what_prints_late_is_not_on_stdout(
    tmp_path: Path, kind: str, late: str
) -> None:
    table, name, rest = _PROJECTS[kind]
    (tmp_path / "pyproject.toml").write_text(table, encoding="utf-8")
    (tmp_path / name).write_text(_LATE[late] + rest, encoding="utf-8")
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg/__init__.py").write_bytes(b"__version__ = '3'\n")
    command = ["project", str(tmp_path), "--allow-build", "--offline", "-o", "-"]
    done = _run("-c", _LOOM, "own", *command)
    assert done.returncode == 0 and json.loads(done.stdout)["@graph"], done.stderr
    assert b"late" in done.stderr


_GUARDED = (
    "import os, sys\n"
    "from pitloom.core.stdout_guard import printing_to_stderr\n"
    "{first}\n"
    "kept = sys.stdout\n"
    "try:\n"
    "    with printing_to_stderr():\n"
    "        print('in python')\n"
    "        kept.write('in kept\\n')\n"
    "        os.write(1, b'in descriptor\\n')\n"
    "        raise KeyError\n"
    "except KeyError:\n"
    "    pass\n"
    "assert sys.stdout is kept\n"
    "print('after')\n"
)


@pytest.mark.parametrize(
    ("first", "out", "err"),
    [
        ("print('before')", "before after", True),
        ("print('before'); os.close(2); sys.stderr = None", "before after", False),
    ],
    ids=["usual", "no-stderr"],
)
def test_stdout_is_given_back(first: str, out: str, err: bool) -> None:
    """What was buffered before stays on it, what was within does not."""
    done = _run("-c", _GUARDED.format(first=first))
    assert done.stdout.decode().splitlines() == out.split(), done.stderr
    said = {"in python", "in kept", "in descriptor"}
    assert set(done.stderr.decode().splitlines()) == (said if err else set())


@pytest.mark.skipif(os.name != "posix", reason="a program needs a stdout on Windows")
def test_no_stdout_is_no_error() -> None:
    first = "os.close(1); os.close(0); sys.stdout = None"
    code = (
        _GUARDED.format(first=first)
        .replace("kept.write", "print")
        .replace("os.write(1", "os.write(2")
    )
    done = _run("-c", code)
    assert (done.returncode, done.stdout) == (0, b""), done.stderr


def test_blocks_of_two_threads_give_it_back() -> None:
    """The one that began first ends first."""
    code = (
        "import threading\n"
        "from pitloom.core.stdout_guard import printing_to_stderr\n"
        "within, end = threading.Event(), threading.Event()\n"
        "def one():\n"
        "    with printing_to_stderr():\n"
        "        within.set()\n"
        "        end.wait()\n"
        "def two():\n"
        "    within.wait()\n"
        "    threading.Timer(0.3, end.set).start()\n"
        "    with printing_to_stderr():\n"
        "        first.join(1)\n"
        "first, second = (threading.Thread(target=t) for t in (one, two))\n"
        "first.start(); second.start(); first.join(); second.join()\n"
        "print('after')\n"
    )
    done = _run("-c", code)
    assert done.stdout.decode().split() == ["after"], done.stderr


@pytest.mark.parametrize(
    "stdout",
    [
        "type('W', (), {'write': lambda self, text: len(text)})()",
        "io.TextIOWrapper(io.BytesIO()); sys.stdout.detach()",
        "io.StringIO(); sys.stdout.close()",
        "None",
    ],
    ids=["no-flush", "detached", "closed", "none"],
)
def test_a_stdout_that_cannot_be_flushed_is_no_error(stdout: str) -> None:
    code = (
        f"import io, sys\nsys.stdout = {stdout}\n"
        "from pitloom.core.stdout_guard import printing_to_stderr\n"
        "with printing_to_stderr():\n    print('within')\n"
        "sys.stdout = sys.__stdout__\n"
    )
    done = _run("-c", code)
    assert (done.returncode, done.stdout) == (0, b""), done.stderr
    assert done.stderr.split() == [b"within"]
