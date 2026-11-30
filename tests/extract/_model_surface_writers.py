# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The SBOM each surface writes for a folder of model files and model
directories, and the message codes it said: one writer for the surface
tests of each read format.

See also: tests/extract/test_tflite_surfaces.py,
tests/extract/test_coreml_surfaces.py and
tests/extract/test_coreml_directory_surfaces.py (its users).
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import (
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.logging_config import CODE_ATTR
from tests._loom_child import run_loom
from tests._model_fixtures import write_model_project
from tests._wheel_models import write_model_wheel
from tests.extract.conftest import make_hook, staged_sbom

#: Every surface: ``loom model FILE``, ``loom model DIR``, the library's
#: model route, the library's project route, the Hatchling hook, a wheel.
SURFACES = ["cli-model", "cli-folder", "library-model", "project", "hook", "wheel"]
#: The surfaces that scan a project or a wheel.
SCANS = ["cli-project", "project", "hook", "wheel"]
#: A message's code at the end of a stderr line.
_CODE = re.compile(rb"\[([a-z0-9/-]+)\]$")


def graph(path: Path) -> list[dict[str, Any]]:
    """The ``@graph`` of the SBOM at *path*."""
    elements: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))[
        "@graph"
    ]
    return elements


def packages(elements: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The AI packages, by the file name their package URL names."""
    return {
        e["software_packageUrl"].split("/", 1)[1].split("?", 1)[0]: e
        for e in elements
        if e.get("type") == "ai_AIPackage"
    }


def variants(elements: list[dict[str, Any]]) -> list[tuple[str, str, str]]:
    """Each ``hasVariant`` relationship: the file names its two AI packages'
    package URLs name, and its comment."""
    names = {
        e["spdxId"]: e["software_packageUrl"].split("/", 1)[1].split("?", 1)[0]
        for e in elements
        if e.get("type") == "ai_AIPackage"
    }
    return [
        (names[e["from"]], names[e["to"][0]], e.get("comment", ""))
        for e in elements
        if e.get("type") == "Relationship" and e.get("relationshipType") == "hasVariant"
    ]


def _stage(folder: dict[str, Path], staged: Path) -> None:
    """Each of *folder* (name: source file or directory) in *staged*."""
    staged.mkdir(parents=True, exist_ok=True)
    for name, source in folder.items():
        if source.is_dir():
            shutil.copytree(source, staged / name)
        else:
            shutil.copyfile(source, staged / name)


def _hook_sbom(project: Path, out: Path) -> None:
    build_data: dict[str, Any] = {}
    hook = make_hook(str(project), {})
    hook.initialize("standard", build_data)
    staged = staged_sbom(build_data)
    assert staged is not None
    shutil.copyfile(staged, out)
    hook.finalize("standard", build_data, "")


def _loom(args: list[str], cwd: Path) -> list[str]:
    done = run_loom(args, cwd)
    assert done.returncode == 0, done.stderr
    return [
        match.group(1).decode()
        for line in done.stderr.splitlines()
        if (match := _CODE.search(line))
    ]


def write_sbom(
    surface: str,
    tmp_path: Path,
    folder: dict[str, Path],
    caplog: pytest.LogCaptureFixture,
) -> tuple[Path, list[str]]:
    """The SBOM *surface* writes for a folder holding *folder* (name:
    source file or directory; a project's under ``demo/``), and the codes
    said: a child's stderr's, or *caplog*'s records since the call (the
    caller sets its level). ``cli-model`` and ``library-model`` name the
    first entry of *folder*."""
    out = tmp_path / "out.spdx3.json"
    staged = tmp_path / "staged"
    _stage(folder, staged)
    caplog.clear()
    codes: list[str] = []
    if surface in ("cli-model", "cli-folder", "library-model"):
        target = staged if surface == "cli-folder" else staged / next(iter(folder))
        if surface == "library-model":
            generate_model_sbom(target, output_path=out)
        else:
            codes = _loom(["model", str(target), "-o", str(out)], tmp_path)
    elif surface == "wheel":
        members = {
            f"demo/{p.relative_to(staged).as_posix()}": p.read_bytes()
            for p in sorted(staged.rglob("*"))
            if p.is_file()
        }
        generate_wheel_sbom(
            write_model_wheel(tmp_path / "dist", members), output_path=out
        )
    else:
        project = write_model_project(tmp_path / "proj", [])
        _stage(folder, project / "demo")
        if surface == "cli-project":
            codes = _loom(["project", str(project), "-o", str(out)], tmp_path)
        elif surface == "project":
            generate_project_sbom(project, output_path=out, offline=True)
        else:
            _hook_sbom(project, out)
    if surface not in ("cli-model", "cli-folder", "cli-project"):
        codes = [getattr(r, CODE_ATTR) for r in caplog.records if hasattr(r, CODE_ATTR)]
    return out, codes
