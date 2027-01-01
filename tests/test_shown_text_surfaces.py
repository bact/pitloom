# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the SBOM shows of a name and a version a project states, on each
surface that builds a project's SBOM: the CLI, the Hatchling hook and the
library.

See also: tests/test_author_surfaces.py (the authors every route reads).
"""

from __future__ import annotations

import json
import re
import struct
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.id_registry import PACKAGE_TYPE, IdRegistry
from tests._author_routes import CREATED, hook_sbom, isolate

pytestmark = pytest.mark.platform

#: A made-up URL with a user and a password.
_URL = "https://ann:fakepw@h.example/x"
#: A model file of the project.
_MODEL = Path("demo", "model.safetensors")


def _cli(target: Path, mp: pytest.MonkeyPatch, *command: str) -> str:
    out = target.parent / "out.spdx3.json"
    command = command or ("project",)
    argv = ["loom", *command, str(target), "--offline", "-o", str(out)]
    mp.setattr(sys, "argv", argv)
    assert __main__.main() == 0
    return out.read_text(encoding="utf-8")


_ROUTES: dict[str, Callable[[Path, pytest.MonkeyPatch], str]] = {
    "cli": _cli,
    "hook": lambda project, _mp: hook_sbom(project),
    "library": lambda project, _mp: generate_project_sbom(
        project, creation_metadata=CREATED, offline=True
    ),
}


@pytest.fixture(name="project")
def _project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    isolate(tmp_path, monkeypatch)
    project = tmp_path / "demo"
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_text("", encoding="utf-8")
    return project


def _state(project: Path, line: str, tail: str = "") -> None:
    text = (
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n'
        f'[project]\nname = "demo"\nversion = "1.0"\n{line}\n'
        f'[tool.hatch.build.targets.wheel]\npackages = ["demo"]\n{tail}'
    )
    (project / "pyproject.toml").write_text(text, encoding="utf-8")


@pytest.mark.parametrize("route", _ROUTES)
@pytest.mark.parametrize("space", ["", r"\t", " "], ids=["none", "tab", "space"])
def test_a_url_in_an_author_name_is_warned_of(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    space: str,
    route: str,
) -> None:
    """The credential warning, however the URL is spaced."""
    name = _URL.replace("//", f"/{space}/")
    _state(project, f'authors = [{{name = "{name}"}}]')
    _ROUTES[route](project, monkeypatch)
    said = capsys.readouterr().err
    assert "[credentials-unsafe/written]" in said
    assert "fakepw" not in said


@pytest.mark.parametrize("route", ["cli", "library"])
def test_an_author_that_is_no_address_is_shown_masked(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    route: str,
) -> None:
    """The line that says an email is refused quotes it (Hatchling refuses it
    itself, before the hook runs)."""
    _state(project, f'authors = [{{email = "{_URL.replace("//", "/ /")}"}}]')
    _ROUTES[route](project, monkeypatch)
    said = capsys.readouterr().err
    assert "h.example/x" in said and "fakepw" not in said


#: What reads the card beside a model file: that of the model alone, and that
#: of a project that ships it.
_CARD_ROUTES: dict[str, Callable[[Path, pytest.MonkeyPatch], str]] = {
    **_ROUTES,
    "cli-model": lambda project, mp: _cli(project / _MODEL, mp, "model", "--enrich"),
    "library-model": lambda project, _mp: generate_model_sbom(
        project / _MODEL, creation_metadata=CREATED, enrich=True
    ),
}


@pytest.mark.parametrize("route", _CARD_ROUTES)
@pytest.mark.parametrize("field", ["datasets", "base_model"])
def test_a_spaced_url_of_a_model_card_is_warned_of(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    field: str,
    route: str,
) -> None:
    """The SBOM states it as written; each line shows it masked."""
    _state(project, "", "[tool.pitloom]\nenrich = true\n")
    spaced = _URL.replace("//", "/ /")
    (project / _MODEL).write_bytes(struct.pack("<Q", 2) + b"{}")
    card = f'---\n{field}: ["{spaced}"]\n---\n# m\n'
    (project / _MODEL).with_name("README.md").write_text(card, encoding="utf-8")
    graph = json.loads(_CARD_ROUTES[route](project, monkeypatch))["@graph"]
    assert spaced in {e.get("name") for e in graph}
    said = capsys.readouterr().err
    assert "[credentials-unsafe/written]" in said and "fakepw" not in said


def _dependency(sbom: str) -> dict[str, Any]:
    (found,) = (
        e
        for e in json.loads(sbom)["@graph"]
        if e["type"] == "software_Package" and e["name"] == "qux"
    )
    return dict(found)


@pytest.mark.parametrize("route", _ROUTES)
def test_a_control_in_a_dependency_version_is_escaped(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    route: str,
) -> None:
    _state(project, r'dependencies = ["qux===a\u001bb\u202ec"]')
    package = _dependency(_ROUTES[route](project, monkeypatch))
    assert package["software_packageVersion"] == r"a\u001bb\u202ec"
    assert package["software_packageUrl"] == "pkg:pypi/qux@a%1Bb%E2%80%AEc"
    (line,) = (s for s in capsys.readouterr().err.splitlines() if "[text-unsafe]" in s)
    assert "software_packageUrl, software_packageVersion" in line


def test_an_ordinary_version_is_written_as_stated(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _state(project, 'dependencies = ["qux==1.0+local"]')
    package = _dependency(_cli(project, monkeypatch))
    assert package["software_packageVersion"] == "1.0+local"
    assert package["software_packageUrl"] == "pkg:pypi/qux@1.0%2Blocal"
    assert "[text-unsafe]" not in capsys.readouterr().err


def test_one_registry_id_on_every_route_and_in_a_merge(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An entry of a version stored raw, and a fragment that states it raw,
    are of the package each route writes escaped."""
    registry = IdRegistry.new("https://example.org/reg")
    entry = registry.register(PACKAGE_TYPE, "qux@a\x1bb")
    file = project / "loom-id-registry.json"
    registry.save(file)
    stored = file.read_text(encoding="utf-8")
    assert r"qux@a\\u001bb" in stored
    stored = stored.replace(r"a\\u001bb", r"a\u001bb")
    file.write_text(stored, encoding="utf-8")
    tail = """[tool.pitloom]
id-registry = "loom-id-registry.json"
update-id-registry = false
"""
    stated = 'dependencies = ["qux===a\\u001bb"]'
    _state(project, stated, tail)
    sboms = [run(project, monkeypatch) for run in _ROUTES.values()]
    assert {_dependency(sbom)["spdxId"] for sbom in sboms} == {entry}

    raw = sboms[0].replace(r"a\\u001bb", r"a\u001bb")
    assert raw != sboms[0]
    # Another document: the SBOM of the project itself is not merged into it.
    raw, renamed = re.subn(
        r"demo-[0-9a-f-]{36}", f"part-{'1' * 8}{'-1111' * 3}-{'1' * 12}", raw
    )
    assert renamed
    (project / "part.json").write_text(raw, encoding="utf-8")
    _state(project, stated, tail + '[tool.pitloom.fragment]\nfiles = ["part.json"]\n')
    capsys.readouterr()
    merged = _dependency(_cli(project, monkeypatch))
    assert merged["spdxId"] == entry
    assert merged["software_packageVersion"] == r"a\u001bb"
    said = capsys.readouterr().err
    assert "FILE=part.json" in said and "[fragment-unusable]" not in said
    assert "-conflict" not in said
