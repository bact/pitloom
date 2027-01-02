# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Wording of the ``id-registry`` config hint `id generate`/`id import` log
after creating a registry the project does not declare: "add to" when the
config table sets no ``id-registry``, "change ... to" when it already sets
a different one (pasting a second key would make ``pyproject.toml``
invalid TOML).

See also: test_cli_id_setup_cfg_hint_quoting.py (the setup.cfg value
quoting), test_cli_id_config_errors.py (when the hint is suppressed).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.cli.id import _run_id_command
from pitloom.cli.parser import _build_parser
from pitloom.core import project_file

_PYPROJECT = '[project]\nname = "demo"\nversion = "0.1.0"\n'
_SETUP_CFG = "[metadata]\nname = demo\nversion = 0.1.0\n"
_EMPTY_SBOM = (
    '{"@context": "https://spdx.org/rdf/3.0.1/spdx-context.jsonld", "@graph": []}'
)

#: (config file, its contents with a different declared key or none,
#: the expected hint's tail after "to use this registry, ").
_CASES = {
    "pyproject-add": (
        "pyproject.toml",
        _PYPROJECT,
        'add to [tool.pitloom] in pyproject.toml: id-registry = "new.json"',
    ),
    "pyproject-change": (
        "pyproject.toml",
        _PYPROJECT + '\n[tool.pitloom]\nid-registry = "old.json"\n',
        "change id-registry in [tool.pitloom] in pyproject.toml to: "
        'id-registry = "new.json"',
    ),
    "setup-cfg-add": (
        "setup.cfg",
        _SETUP_CFG,
        "add to [tool:pitloom] in setup.cfg: id-registry = new.json",
    ),
    "setup-cfg-change": (
        "setup.cfg",
        _SETUP_CFG + "\n[tool:pitloom]\nid-registry = old.json\n",
        "change id-registry in [tool:pitloom] in setup.cfg to: id-registry = new.json",
    ),
}


#: Of a project whose settings are not read: its file, its contents and whether
#: there is a file that could hold them.
_UNREAD = {
    "malformed": ("pyproject.toml", "not [ valid", True),
    "over-cap": ("setup.cfg", _SETUP_CFG + "# x\n" * 100, True),
    "setup-cfg-without-a-name": (
        "setup.cfg",
        "[flake8]\nmax-line-length = 88\n\n[tool:pitloom:creation]\n",
        True,
    ),
    "setup-cfg-without-settings": (
        "setup.cfg",
        "[flake8]\nmax-line-length = 88\n",
        False,
    ),
    "setup-py-without-a-name": (
        "setup.py",
        "import setuptools\nsetuptools.setup()\n",
        False,
    ),
    "setup-py-over-cap": ("setup.py", "# x\n" * 200, False),
}


def _hints(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if "to use this registry" in r.getMessage()
    ]


def _run_id(tmp_path: Path, command: str) -> int:
    registry = str(tmp_path / "new.json")
    if command == "generate":
        argv = ["id", "generate", "--project-dir", str(tmp_path), "-o", registry]
    else:
        sbom = tmp_path / "external.spdx3.json"
        sbom.write_text(_EMPTY_SBOM, encoding="utf-8")
        argv = ["id", "import", str(sbom), "--id-registry", registry]
    return _run_id_command(_build_parser().parse_args(argv))


@pytest.mark.parametrize("command", ["generate", "import"])
@pytest.mark.parametrize(
    ("config", "contents", "tail"), _CASES.values(), ids=list(_CASES)
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_hint_adds_or_changes_the_key(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    command: str,
    config: str,
    contents: str,
    tail: str,
) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "a.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / config).write_text(contents, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    with caplog.at_level("INFO"):
        assert _run_id(tmp_path, command) == 0

    assert _hints(caplog) == [f"ID registry: to use this registry, {tail}"]


@pytest.mark.parametrize(
    ("settings", "tail"),
    [
        ("", "pyproject-add"),
        ("[tool.pitloom]\nid-registry = 'old.json'\n", "pyproject-change"),
        ("[tool.pitloom]\nid-registry = 'new.json'\n", None),
    ],
    ids=["add", "change", "declared"],
)
def test_the_settings_of_a_project_with_no_name_are_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    settings: str,
    tail: str | None,
) -> None:
    """Beside a ``setup()`` that states none."""
    build = "[build-system]\nrequires = ['setuptools']\n"
    (tmp_path / "pyproject.toml").write_text(build + settings, encoding="utf-8")
    (tmp_path / "setup.py").write_text(
        _UNREAD["setup-py-without-a-name"][1], encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)

    args = _build_parser().parse_args(["id", "generate", "setup.py", "-o", "new.json"])
    with caplog.at_level("INFO"):
        assert _run_id_command(args) == 0

    hint = [] if tail is None else [f"to use this registry, {_CASES[tail][2]}"]
    assert [text.removeprefix("ID registry: ") for text in _hints(caplog)] == hint
    assert "option-no-effect" not in [
        vars(r).get("pitloom_code") for r in caplog.records
    ]


@pytest.mark.parametrize("value", ["new.json", "old.json"], ids=["same", "other"])
@pytest.mark.parametrize(
    ("pyproject", "table", "said"),
    [
        ("", "tool:pitloom", True),
        ("", "tool:pitloom:creation", True),
        ("", "flake8", False),
        ("[tool.pitloom]\n", "tool:pitloom", False),
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_settings_in_the_setup_cfg_of_a_project_with_no_name_are_said_unread(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    value: str,
    pyproject: str,
    table: str,
    said: bool,
) -> None:
    """No advice to add to ``pyproject.toml`` what ``setup.cfg`` may have."""
    build = "[build-system]\nrequires = ['setuptools']\n"
    (tmp_path / "pyproject.toml").write_text(build + pyproject, encoding="utf-8")
    settings = f"[{table}]\nid-registry = {value}\n"
    (tmp_path / "setup.cfg").write_text(settings, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    args = _build_parser().parse_args(["id", "generate", "setup.cfg", "-o", "new.json"])
    with caplog.at_level("INFO"):
        assert _run_id_command(args) == 0

    assert len(_hints(caplog)) == (not said)
    codes = [vars(r).get("pitloom_code") for r in caplog.records]
    assert codes.count("option-no-effect") == said


#: How each command names the project, and what of its settings is then said not
#: to be read.
_NAMED = {
    "generate": (["id", "generate", "src"], "project settings"),
    "generate-project-dir": (
        ["id", "generate", "--project-dir", "."],
        "url-credentials",
    ),
    "generate-refuse": (
        ["id", "generate", "--project-dir", ".", "--refuse-url-credentials"],
        "project settings",
    ),
    "import": (["id", "import", "src/sbom.json"], "project settings"),
}


@pytest.mark.parametrize(("argv", "unread"), _NAMED.values(), ids=list(_NAMED))
@pytest.mark.parametrize(
    ("config", "contents", "has_settings"), _UNREAD.values(), ids=list(_UNREAD)
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_settings_that_were_not_read_are_said_and_not_pointed_at(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    argv: list[str],
    unread: str,
    config: str,
    contents: str,
    has_settings: bool,
) -> None:
    """They may have the key already, or be in another file."""
    monkeypatch.setattr(project_file, "PROJECT_FILE_MAX_BYTES", 300)
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "sbom.json").write_text(_EMPTY_SBOM, encoding="utf-8")
    (tmp_path / config).write_text(contents, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    args = _build_parser().parse_args([*argv, "-o", "new.json"])
    with caplog.at_level("INFO"):
        assert _run_id_command(args) == 0

    add = _CASES["pyproject-add"][2]
    hint = f"ID registry: to use this registry, {add}"
    assert _hints(caplog) == ([] if has_settings else [hint])
    said = [
        r.getMessage().split(": ")[2]
        for r in caplog.records
        if vars(r).get("pitloom_code") == "option-no-effect"
    ]
    assert said == [f"{unread} not read"] * has_settings
