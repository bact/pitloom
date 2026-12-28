# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A creation tool given with no creation tool: the two flags are an error;
in a configuration ``no-creation-tool`` wins, said by the run that writes no
tool for it.

See also: :mod:`tests.cli.test_cli_options_silently_ignored`.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from tests.assemble.conftest import _make_dummy_wheel
from tests.extract.conftest import make_hook

pytestmark = pytest.mark.platform

_GGUF = (
    Path(__file__).parents[1] / "fixtures/aimodels/gguf/ggml-vocab-phi-3.gguf"
).resolve()
_WHEEL = "w/p-1-py3-none-any.whl"
_NO_TOOL = "[tool.pitloom.creation]\nno-creation-tool = {none}\n"
_TOOL = '[[tool.pitloom.creation-tool]]\nname = "foo"\n'
_PAIR = _NO_TOOL.format(none="true") + _TOOL
_NONE_WINS = (
    "tool.pitloom.creation-tool has no effect with tool.pitloom.creation."
    "no-creation-tool = true, which wins: no creation tool is recorded "
    "[option-no-effect]"
)


@pytest.fixture(name="here", autouse=True)
def _here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The current folder: a project ``p``, its wheel and a model."""
    _project(tmp_path / "p", _PAIR)
    _make_dummy_wheel(tmp_path / "w", "p", "1")
    (tmp_path / "m.gguf").write_bytes(_GGUF.read_bytes())
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _project(root: Path, table: str) -> None:
    (root / "src" / "p").mkdir(parents=True, exist_ok=True)
    (root / "src" / "p" / "__init__.py").write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "p"\nversion = "1"\n[tool.pitloom]\n{table}',
        encoding="utf-8",
    )


class _Loom:
    """``loom`` run in process."""

    def __init__(
        self, patch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._patch = patch
        self._capsys = capsys
        #: The stdout of the last run.
        self.out = ""

    def __call__(self, *argv: str, status: int = 0) -> list[str]:
        """The stderr lines of a run that exits *status*."""
        self._patch.setattr(sys, "argv", ["loom", *argv])
        try:
            found = __main__.main()
        except SystemExit as exc:
            found = int(exc.code or 0)
        captured = self._capsys.readouterr()
        assert found == status, captured.err
        self.out = captured.out
        return captured.err.splitlines()

    def said(self) -> list[str]:
        """The lines about the pair since the last call."""
        return _about(self._capsys.readouterr().err.splitlines())


def _about(lines: list[str]) -> list[str]:
    return [line for line in lines if "creation-tool has no effect" in line]


@pytest.fixture(name="loom")
def _loom(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> _Loom:
    return _Loom(monkeypatch, capsys)


@pytest.mark.parametrize("flipped", [False, True])
@pytest.mark.parametrize("command", [["project", "p"], ["model", "m.gguf"], ["env"]])
def test_a_creation_tool_with_no_creation_tool_is_refused(
    here: Path, loom: _Loom, command: list[str], flipped: bool
) -> None:
    pair = [["--creation-tool", "foo"], ["--no-creation-tool"]]
    first, second = pair[::-1] if flipped else pair
    line = loom(*command, *first, *second, "-o", "o.json", status=2)[-1]
    assert line == (
        f"ERROR: loom {command[0]}: argument {second[0]}: not allowed with "
        f"argument {first[0]} [option-conflict]"
    )
    assert not (here / "o.json").exists()


@pytest.mark.parametrize("command", ["project", "env", "embed-wheel"])
def test_the_flags_stay_under_their_heading_in_the_help(
    loom: _Loom, command: str
) -> None:
    """A mutually exclusive group in a parent parser lost it before 3.13."""
    loom(command, "--help")
    section = loom.out.partition("Creator metadata:\n")[2].partition("\n\n")[0]
    for flag in ("--creator-name", "--creation-tool", "--no-creation-tool"):
        assert f"  {flag}" in section
        assert loom.out.count(f"\n  {flag} ") + loom.out.count(f"\n  {flag}\n") == 1


@pytest.mark.parametrize(
    ("config", "tools", "said"),
    [
        (_PAIR, [], 1),
        (_PAIR + _TOOL, [], 1),
        (_NO_TOOL.format(none="false") + _TOOL, ["foo"], 0),
        (_NO_TOOL.format(none="true"), [], 0),
        ("creation-tool = []\n" + _NO_TOOL.format(none="true"), [], 0),
    ],
    ids=["both", "two-tools", "false", "no-tool", "empty-list"],
)
def test_no_creation_tool_wins_in_a_configuration_and_says_so(
    here: Path, loom: _Loom, config: str, tools: list[str], said: int
) -> None:
    """The command, the library and the hook."""
    _project(here / "p", config)
    warned = _about(loom("project", "p", "--offline", "-o", "o.json"))
    assert len(warned) == said
    for line in warned:
        assert line.startswith("WARNING: Options: ")
        assert line.endswith(f"pyproject.toml: {_NONE_WINS}")
    assert _tools(here / "o.json") == tools
    # Each its own project: one configuration is said once a process.
    _project(here / "library", config)
    generate_project_sbom(here / "library", offline=True)
    assert len(loom.said()) == said
    _project(here / "hook", config)
    make_hook(str(here / "hook"), {}).initialize("standard", {})
    assert len(loom.said()) == said


def _tools(sbom: Path) -> list[str]:
    graph = json.loads(sbom.read_text(encoding="utf-8"))["@graph"]
    return [e["name"] for e in graph if e["type"] == "Tool"]


@pytest.mark.parametrize(
    ("flags", "said"),
    [([], 1), (["--creation-tool", "X"], 0), (["--no-creation-tool"], 0)],
    ids=["none", "tool", "no-tool"],
)
@pytest.mark.parametrize(
    "command",
    [["project", "p"], ["embed-wheel", _WHEEL, "--project-dir", "p"]],
    ids=["project", "embed-wheel"],
)
def test_a_flag_over_the_pair_settles_it_quietly(
    here: Path, loom: _Loom, command: list[str], flags: list[str], said: int
) -> None:
    lines = loom(*command, *flags, "--offline", "-o", "o.json")
    assert len(_about(lines)) == said
    assert _tools(here / "o.json") == [flag for flag in flags if flag == "X"]


def test_a_run_that_writes_no_sbom_says_nothing(loom: _Loom) -> None:
    for argv in (
        ["id", "generate", "--project-dir", "p", "-o", "r.json"],
        ["fragment", "list", "--project-dir", "p"],
    ):
        assert not _about(loom(*argv))


def test_each_project_of_a_process_is_said_once(here: Path, loom: _Loom) -> None:
    """Also by the hook, which names every project's file the same."""
    shutil.copytree(here / "p", here / "q")
    for _ in range(2):
        for name in ("p", "q"):
            generate_project_sbom(here / name, offline=True)
    said = loom.said()
    assert len(said) == len(set(said)) == 2
    for name in ("p", "q"):
        _project(here / f"h{name}", _PAIR)
        make_hook(str(here / f"h{name}"), {}).initialize("standard", {})
    assert len(loom.said()) == 2


def test_no_creation_tool_wins_in_setup_cfg(here: Path, loom: _Loom) -> None:
    (here / "p" / "pyproject.toml").unlink()
    (here / "p" / "setup.cfg").write_text(
        "[metadata]\nname = p\nversion = 1\n[tool:pitloom:creation]\n"
        "no-creation-tool = true\ncreation-tool = foo\n",
        encoding="utf-8",
    )
    (line,) = _about(loom("project", "p", "--offline", "-o", "o.json"))
    assert line.endswith(f"setup.cfg: {_NONE_WINS}")
