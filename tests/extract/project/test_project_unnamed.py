# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One ``project-name-missing`` ``WARNING:`` for a project, sdist or wheel
whose SBOM is written with no name.

See also: tests/extract/project/test_project_name_required.py (a project
refused for it).
"""

from __future__ import annotations

import io
import json
import logging
import tarfile
import zipfile
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.core.config import PitloomConfig
from pitloom.core.document import UNKNOWN_NAME
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from pitloom.extract.project._project_unnamed import warn_project_unnamed
from tests._code_records import coded
from tests._wheel_fixtures import run_cli

pytestmark = pytest.mark.platform  # FILE= paths in the lines

_CODE = "project-name-missing"
_SETUPTOOLS = '[build-system]\nrequires = ["setuptools"]\n'
#: Poetry's settings beside another backend, which does not read them.
_POETRY = _SETUPTOOLS + '[tool.poetry]\nversion = "1.0"\n'
_NO_PACKAGE = "[tool.poetry]\npackage-mode = false\n"
_SETUP_PY = 'from setuptools import setup\nsetup(name="demo", version="1")\n'
_LOCK = (
    '[[package]]\nname = "requests"\nversion = "2.31.0"\ngroups = ["main"]\n'
    '[metadata]\nlock-version = "2.1"\n'
)
_NO_NAME = "neither [tool.poetry] nor [project] has a project name"
_NO_TABLE = "no project name: it has no [project] table and no [tool.poetry] settings"


def _project(root: Path, text: str, **others: str) -> Path:
    root.mkdir()
    (root / "pyproject.toml").write_text(text, encoding="utf-8")
    for name, body in others.items():
        path = root / name.replace("_", ".")
        path.write_text(body, encoding="utf-8")
    return root


@pytest.mark.parametrize("surface", ["cli", "library"])
@pytest.mark.parametrize(
    ("text", "others", "why"),
    [
        (_POETRY, {}, _NO_NAME),
        (_NO_PACKAGE, {}, _NO_NAME),
        # The read of the lock says the same: still one line.
        (
            _NO_PACKAGE + "[tool.pitloom]\nuse-lockfile = true\n",
            {"poetry_lock": _LOCK},
            _NO_NAME,
        ),
        # Nothing of [tool.poetry] but its lock is read: said with a name too.
        (
            _NO_PACKAGE + "[tool.pitloom]\nuse-lockfile = true\n",
            {"poetry_lock": _LOCK, "setup_py": _SETUP_PY},
            _NO_NAME,
        ),
        ("", {}, _NO_TABLE),
        ('[build-system]\nrequires = ["x"]\n', {}, _NO_TABLE),
        ("[tool.poetry]\n", {}, _NO_TABLE),
        (_POETRY + 'name = "demo"\n', {}, None),
        (_POETRY, {"setup_cfg": "[metadata]\nname = demo\nversion = 1\n"}, None),
    ],
    ids=[
        "poetry",
        "package-mode",
        "lock",
        "lock-setup-py-names",
        "empty",
        "build-system",
        "empty-poetry",
        "named",
        "setup-cfg-names",
    ],
)
# pylint: disable-next=too-many-arguments
def test_an_unnamed_project_is_said_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    *,
    surface: str,
    text: str,
    others: dict[str, str],
    why: str | None,
) -> None:
    root = _project(tmp_path / "p", text, **others)
    out = tmp_path / "o.json"
    if surface == "cli":
        run = run_cli(monkeypatch, capsys, "project", root, "-o", out, "--offline")
        assert run.status == 0
        lines = run.err
    else:
        generate_project_sbom(root, output_path=out, offline=True)
        lines = capsys.readouterr().err.splitlines()
    assert json.loads(out.read_text(encoding="utf-8"))["@graph"]
    path = root / "pyproject.toml"
    expected = [] if why is None else [f"WARNING: FILE={path}: {why} [{_CODE}]"]
    assert [line for line in lines if line.endswith(f"[{_CODE}]")] == expected


def test_a_name_a_library_caller_gives_is_no_missing_one(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    root = _project(tmp_path / "p", _POETRY)
    for name in ("given", ""):
        caplog.clear()
        generate_project_sbom(
            root,
            output_path=tmp_path / "o.json",
            project_metadata=ProjectMetadata(name=name),
            pitloom_config=PitloomConfig(),
            offline=True,
        )
        said = [code for code, _ in coded(caplog)]
        assert (_CODE in said) is (not name)


def test_an_empty_name_given_beside_a_project_table_has_no_cause_to_say(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    root = _project(tmp_path / "p", '[project]\nname = "demo"\nversion = "1"\n')
    warn_project_unnamed(root, ProjectMetadata(name=""))
    assert not caplog.records


def test_a_read_for_its_metadata_alone_says_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """An embed reads a project for its config and authors, not its name."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        assert not read_project(_project(tmp_path / "p", _POETRY))[0].name
    assert _CODE not in [code for code, _ in coded(caplog)]


def test_metadata_given_beside_a_broken_pyproject_still_gives_an_sbom(
    tmp_path: Path,
) -> None:
    """The look for a cause ends no run."""
    root = _project(tmp_path / "p", "[[[")
    out = tmp_path / "o.json"
    generate_project_sbom(
        root,
        output_path=out,
        project_metadata=ProjectMetadata(name=""),
        pitloom_config=PitloomConfig(),
        offline=True,
    )
    assert out.is_file()


_SDIST_LINE = (
    "no project name read from PKG-INFO or the [project] table of "
    f"pyproject.toml; the SBOM names it '{UNKNOWN_NAME}'"
)
_CORE = "Metadata-Version: 2.1\nVersion: 1\n"


def _sdist(path: Path, members: dict[str, str]) -> Path:
    with tarfile.open(path, "w:gz") as tar:
        for name, text in {"x.py": "", **members}.items():
            info = tarfile.TarInfo(f"x-1/{name}")
            info.size = len(text.encode())
            tar.addfile(info, io.BytesIO(text.encode()))
    return path


@pytest.mark.parametrize(
    ("members", "named"),
    [
        ({}, False),
        ({"PKG-INFO": _CORE}, False),
        ({"PKG-INFO": _CORE + "Name: UNKNOWN\n"}, False),
        ({"pyproject.toml": _POETRY}, False),
        ({"PKG-INFO": _CORE + "Name: unknown\n"}, True),
        ({"pyproject.toml": '[project]\nname = "x"\n'}, True),
    ],
    ids=["bare", "no-name", "placeholder", "poetry", "named-unknown", "pyproject"],
)
def test_an_sdist_with_no_name_is_said_once(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    members: dict[str, str],
    *,
    named: bool,
) -> None:
    sdist = _sdist(tmp_path / "x-1.tar.gz", members)
    out = tmp_path / "o.json"
    generate_project_sbom(sdist, output_path=out, offline=True)
    said = [ln for ln in capsys.readouterr().err.splitlines() if _CODE in ln]
    line = f"WARNING: ARCHIVE='{sdist.name}': {_SDIST_LINE} [{_CODE}]"
    assert said == ([] if named else [line])
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    names = {e.get("name") for e in graph if e["type"] == "software_Package"}
    assert (UNKNOWN_NAME in names) is ("pyproject.toml" not in members or not named)


@pytest.mark.parametrize("name", [None, "unknown"], ids=["absent", "stated"])
def test_a_wheel_with_no_name_is_said_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str | None
) -> None:
    wheel = tmp_path / "x-1-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("x.py", "")
        stated = _CORE + (f"Name: {name}\n" if name else "")
        archive.writestr("x-1.dist-info/METADATA", stated)
    generate_wheel_sbom(wheel, output_path=tmp_path / "o.json", offline=True)
    said = [ln for ln in capsys.readouterr().err.splitlines() if _CODE in ln]
    line = (
        f"WARNING: ARCHIVE='{wheel.name}': no project name in its METADATA; "
        f"the SBOM names it '{UNKNOWN_NAME}' [{_CODE}]"
    )
    assert said == ([] if name else [line])
