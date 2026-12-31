# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""No surface that reads a project folder runs the project's own code unless
a build is allowed: each command and library function, an sdist, and the
Hatchling build hook, which runs inside a build and is not changed.

See also: :mod:`tests.core.models_wheel.test_models_wheel_clone_code` (each
setting that names code) and
:mod:`tests.core.models_wheel.test_models_wheel_local_code` (what stays).
"""

from __future__ import annotations

import json
import logging
import sys
import tarfile
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest import mock

import pytest

from pitloom.__main__ import main
from pitloom.assemble import generate, generate_project_sbom
from pitloom.core.build_options import BuildOptions
from pitloom.core.config_cascade import ConfigOverrides
from pitloom.embed import EmbedFileCache, embed_wheel_sbom
from pitloom.logging_config import CODE_ATTR
from tests._git_http_server import git
from tests.assemble.conftest import _make_dummy_wheel
from tests.extract.conftest import make_hook

pytestmark = pytest.mark.platform

_CODE = "config-unsafe/project-code"
_PROJECT = """\
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
[project]
name = "demo"
version = "1.0.0"
[tool.hatch.metadata.hooks.custom]
"""
_HOOK = """\
import pathlib
from hatchling.metadata.plugin.interface import MetadataHookInterface
pathlib.Path({marker!r}).write_text("x")
class Hook(MetadataHookInterface):
    def update(self, metadata):
        pass
"""


@pytest.fixture(name="project")
def _project(tmp_path: Path) -> Path:
    """A project whose metadata hook writes ``RAN`` beside it."""
    root = tmp_path / "demo-1.0.0"
    (root / "demo").mkdir(parents=True)
    (root / "demo" / "__init__.py").write_text("", encoding="utf-8")
    (root / "pyproject.toml").write_text(_PROJECT, encoding="utf-8")
    hook = _HOOK.format(marker=str(tmp_path / "RAN"))
    (root / "hatch_build.py").write_text(hook, encoding="utf-8")
    return root


def _loom(*args: str) -> Callable[[Path, bool], object]:
    """The command *args* on the project (``{project}``), its wheel
    (``{wheel}``) and an output (``{out}``)."""

    def run(project: Path, allow: bool) -> object:
        places = {
            "project": str(project),
            "wheel": str(_make_dummy_wheel(project.parent, "demo", "1.0.0")),
            "out": str(project.parent / "sbom.json"),
        }
        flags = ["--offline", *(["--allow-build"] if allow else [])]
        argv = ["loom", *(arg.format(**places) for arg in args), *flags]
        with mock.patch("sys.argv", argv):
            return main()

    return run


def _embed(project: Path, allow: bool, wheels: str = "a") -> None:
    """Embed into *wheels* as one batch, their project read once."""
    with EmbedFileCache() as cache:
        for name in wheels:
            embed_wheel_sbom(
                _make_dummy_wheel(project.parent / name, "demo", "1.0.0"),
                project_dir=project,
                overrides=ConfigOverrides(build_options=BuildOptions(allow=allow)),
                file_cache=cache,
            )


_SURFACES: dict[str, Callable[[Path, bool], object]] = {
    "loom-project": _loom("project", "{project}", "-o", "{out}"),
    "loom-generate": _loom("generate", "{project}", "-o", "{out}"),
    "loom-embed-wheel": _loom("embed-wheel", "{wheel}", "--project-dir", "{project}"),
    "generate_project_sbom": lambda project, allow: generate_project_sbom(
        project, build_options=BuildOptions(allow=allow)
    ),
    "generate": lambda project, allow: generate(
        str(project), build_options=BuildOptions(allow=allow)
    ),
    "embed_wheel_sbom": _embed,
    "embed_wheel_sbom-batch": lambda project, allow: _embed(project, allow, "ab"),
}


@pytest.mark.parametrize("allow", [False, True], ids=["default", "allowed"])
@pytest.mark.parametrize("surface", _SURFACES)
def test_a_surface_runs_the_projects_code_only_if_allowed(
    project: Path,
    capfd: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    surface: str,
    allow: bool,
) -> None:
    _SURFACES[surface](project, allow)
    capfd.readouterr()
    said = [r for r in caplog.records if getattr(r, CODE_ATTR, None) == _CODE]
    assert (project.parent / "RAN").exists() is allow
    assert len(said) == (0 if allow else 1)


_PDM = """\
[build-system]
requires = ["pdm-backend"]
build-backend = "pdm.backend"
[project]
name = "demo"
dynamic = ["version"]
[tool.pdm.version]
source = "scm"
version_format = "demo_format:write"
"""


@pytest.mark.parametrize("allow", [False, True], ids=["default", "allowed"])
@pytest.mark.parametrize("surface", _SURFACES)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_surface_resolves_a_version_with_code_only_if_allowed(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    surface: str,
    allow: bool,
) -> None:
    """PDM's ``version_format``; the line names the surface's own option. An
    embed takes its version from the wheel: it asks for none."""
    monkeypatch.delenv("PDM_BUILD_SCM_VERSION", raising=False)
    monkeypatch.delitem(sys.modules, "demo_format", raising=False)
    (project / "hatch_build.py").unlink()
    (project / "pyproject.toml").write_text(_PDM, encoding="utf-8")
    ran = str(project.parent / "RAN")
    (project / "demo_format.py").write_text(
        f"open({ran!r}, 'w').close()\ndef write(version):\n    return '1.0.0'\n",
        encoding="utf-8",
    )
    git(project, "init", "-q")
    git(project, "add", "-A")
    git(project, "commit", "-qm", "x")
    git(project, "tag", "v3.1")
    given = _SURFACES[surface](project, allow)
    capfd.readouterr()
    sys.modules.pop("demo_format", None)
    embeds = "embed" in surface
    assert (project.parent / "RAN").exists() is (allow and not embeds)
    said = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "dynamic-field-needs-build"
    ]
    option = "--allow-build" if surface.startswith("loom") else "BuildOptions.allow"
    assert len(said) == (0 if allow or embeds else 1)
    assert all(f"is not resolved without {option}, as" in line for line in said)
    if isinstance(given, str):
        assert ('"software_packageVersion":"1.0.0"' in "".join(given.split())) is allow


@pytest.mark.parametrize("allow", [False, True], ids=["default", "allowed"])
@pytest.mark.parametrize("surface", _SURFACES)
def test_a_surface_applies_a_version_pattern_only_if_allowed(
    project: Path,
    capfd: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    surface: str,
    allow: bool,
) -> None:
    """Hatchling's ``pattern`` of the project's own, as PDM's above."""
    (project / "hatch_build.py").unlink()
    (project / "demo" / "v.py").write_text("V = '1.0.0'\n", encoding="utf-8")
    text = _PROJECT.replace('version = "1.0.0"', 'dynamic = ["version"]')
    table = """version]\npath = "demo/v.py"\npattern = "V = '(?P<version>.+)'"\n"""
    text = text.replace("metadata.hooks.custom]\n", table)
    (project / "pyproject.toml").write_text(text, encoding="utf-8")
    given = _SURFACES[surface](project, allow)
    capfd.readouterr()
    embeds = "embed" in surface
    said = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, "").startswith("dynamic-field")
    ]
    option = "--allow-build" if surface.startswith("loom") else "BuildOptions.allow"
    assert len(said) == (0 if allow or embeds else 1)
    assert all(f"is not resolved without {option};" in line for line in said)
    if isinstance(given, str):
        assert ('"software_packageVersion":"1.0.0"' in "".join(given.split())) is allow


def test_an_sdist_runs_no_code_and_says_nothing(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Its files are the archive's own list: nothing is left out."""
    (project / "PKG-INFO").write_text(
        "Metadata-Version: 2.1\nName: demo\nVersion: 1.0.0\n", encoding="utf-8"
    )
    sdist = project.parent / "demo-1.0.0.tar.gz"
    with tarfile.open(sdist, "w:gz") as archive:
        archive.add(project, "demo-1.0.0")
    assert "hatch_build.py" in generate(str(sdist))
    assert not (project.parent / "RAN").exists()
    assert not [r for r in caplog.records if getattr(r, CODE_ATTR, None) == _CODE]


def test_the_build_hook_leaves_nothing_out(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """It runs in a build the user started, whose code runs anyway."""
    hook = make_hook(str(project), {})
    data: dict[str, Any] = {}
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        hook.initialize("standard", data)
    hook.finalize("standard", data, "")
    assert (project.parent / "RAN").exists()
    assert not [r for r in caplog.records if getattr(r, CODE_ATTR, None) == _CODE]


def test_the_sbom_states_the_same_version_and_files(project: Path) -> None:
    """Leaving the hook out changes no file and no version here."""

    def stated(allow: bool) -> list[tuple[str, str]]:
        text = generate_project_sbom(project, build_options=BuildOptions(allow=allow))
        return sorted(
            (element.get("name", ""), element.get("software_packageVersion", ""))
            for element in json.loads(text)["@graph"]
            if element["type"] in {"software_File", "software_Package"}
        )

    assert stated(False) == stated(True)
    assert ("demo", "1.0.0") in stated(False)
