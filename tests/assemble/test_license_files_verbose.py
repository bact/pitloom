# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``-v`` on the command line prints what the licence files of a dependency
gave, on every command that reads dependencies, and warns only where nothing
more is printed.

See also: tests/assemble/test_license_files_said.py (the lines) and
tests/cli/test_cli_kv_stdout.py (the other output of ``-v``).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from pitloom.__main__ import main
from pitloom.core.project import ProjectMetadata
from pitloom.extract.env import Environment
from tests._installed_dependency import demo_project, install
from tests._raw_archive import write_raw_zip
from tests._root_licence import MIT_TEXT

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_LINE = "INFO: FILE=loomdep-1.0.dist-info/licenses/LICENSE: licence file read as MIT"
#: ``loomdep`` as pipdeptree lists it.
_PACKAGE = {
    "package": {
        "key": "loomdep",
        "package_name": "loomdep",
        "installed_version": "1.0",
    },
    "dependencies": [],
}
_NO_EFFECT = "-v/--verbose has no effect"


def _wheel(tmp: Path) -> Path:
    info = "demo-1.0.dist-info"
    head = b"Metadata-Version: 2.4\nName: demo\nVersion: 1.0\nRequires-Dist: loomdep\n"
    members = {
        "demo/__init__.py": b"",
        f"{info}/METADATA": head,
        f"{info}/WHEEL": b"Wheel-Version: 1.0\nTag: py3-none-any\n",
        f"{info}/RECORD": b"",
    }
    return write_raw_zip(tmp / "demo-1.0-py3-none-any.whl", members)


def _run(argv: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.argv", ["loom", *argv])
    assert main() == 0


@pytest.mark.parametrize("verbose", [True, False])
@pytest.mark.parametrize(
    "command",
    ["project", "wheel", "env", "embed-wheel", "generate", "generate wheel"]
    + ["generate env"],
)
def test_verbose_says_what_a_dependency_file_gave(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: str,
    verbose: bool,
) -> None:
    site = install(tmp_path / "site", "", {"licenses/LICENSE": MIT_TEXT})
    monkeypatch.syspath_prepend(str(site))
    monkeypatch.chdir(tmp_path)
    name, _, target = command.partition(" ")
    if target == "wheel" or name in ("wheel", "embed-wheel"):
        name = f"{name} {_wheel(tmp_path)}"
    elif "env" in command:
        # the environment is the one package, not the test run's own
        monkeypatch.setattr(
            "pitloom.assemble._generators_env.read_environment",
            lambda: Environment(
                ProjectMetadata(name="env", version="0"), [_PACKAGE], sys.executable
            ),
        )
        name = command
    else:
        name = f"{name} {demo_project(tmp_path)}"
    argv = [*name.split(" ", 1), "--offline", "-o", str(tmp_path / "o.json")]
    _run([*argv, *["-v"] * verbose], monkeypatch)
    err = capsys.readouterr().err
    assert err.splitlines().count(_LINE) == int(verbose)
    assert _NO_EFFECT not in err


def test_verbose_for_a_model_prints_what_loom_model_prints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    file = Path(__file__).parents[1] / "fixtures/aimodels/gguf/ggml-vocab-phi-3.gguf"
    argv = [str(file), "--offline", "-o", str(tmp_path / "o.json")]
    said = {}
    for command in ("generate", "model"):
        _run([command, *argv, "-v"], monkeypatch)
        said[command] = capsys.readouterr().err
        _run([command, *argv], monkeypatch)
        quiet = capsys.readouterr().err
        assert "MODEL_FILE" not in quiet and _NO_EFFECT not in quiet
    assert said["generate"] == said["model"]
    assert f"INFO: MODEL_FILE={file}" in said["generate"]


def test_verbose_for_a_model_folder_names_the_file_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "m"
    folder.mkdir()
    file = Path(__file__).parents[1] / "fixtures/aimodels/gguf/ggml-vocab-phi-3.gguf"
    (folder / file.name).write_bytes(file.read_bytes())
    out = str(tmp_path / "o.json")
    _run(["generate", str(folder), "--offline", "-o", out, "-v"], monkeypatch)
    err = capsys.readouterr().err
    assert f"INFO: OUTPUT_PATH={out}" in err
    assert err.count("MODEL_FILE") == 1 and _NO_EFFECT not in err
    assert err.count("reading this AI model file") == 1
