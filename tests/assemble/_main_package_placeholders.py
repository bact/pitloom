# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Shared builders for the main-package placeholder tests: a project on
each surface that reads it (``loom project``, the library API, the
Hatchling hook) and a wheel, each giving its SBOM.

See also: tests/assemble/test_main_package_placeholder_urls.py,
tests/assemble/test_main_package_placeholder_authors.py,
tests/assemble/test_main_package_placeholder_name.py and
tests/assemble/test_main_package_placeholder_licence.py (the users).
"""

from __future__ import annotations

import json
import sys
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom import __main__
from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.core.creation import CreationMetadata
from tests._author_routes import hook_sbom

CREATED = "2026-01-01T00:00:00Z"
_HATCHLING = (
    '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
)

#: Builds the SBOM of the project at a directory through one surface.
Surface = Callable[[Path, pytest.MonkeyPatch, pytest.CaptureFixture[str]], str]


def write_pyproject(root: Path, project: str, package: str = "demo") -> Path:
    """A Hatchling project at *root* whose ``[project]`` table is
    *project* (TOML lines), shipping the package *package*."""
    (root / package).mkdir(parents=True)
    (root / package / "__init__.py").write_bytes(b"")
    text = f"{_HATCHLING}[project]\n{project}"
    (root / "pyproject.toml").write_bytes(text.encode())
    return root


def write_setup_py(root: Path, keywords: str) -> Path:
    """A ``setup.py`` project at *root* calling ``setup(keywords)``."""
    root.mkdir(parents=True, exist_ok=True)
    text = f"from setuptools import setup\nsetup({keywords})\n"
    (root / "setup.py").write_bytes(text.encode())
    return root


def write_wheel(tmp_path: Path, metadata: str, name: str = "demo") -> Path:
    """A wheel of *name* 1.0 with *metadata* (headers after
    ``Metadata-Version``) as its ``METADATA``."""
    wheel = tmp_path / f"{name}-1.0-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as zf:
        zf.writestr(
            f"{name}-1.0.dist-info/METADATA", f"Metadata-Version: 2.1\n{metadata}\n"
        )
        zf.writestr(f"{name}-1.0.dist-info/RECORD", "")
        zf.writestr("demo/__init__.py", "")
    return wheel


def cli_sbom(
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> str:
    """``loom project`` on *root*, written to stdout; its stderr is left
    for the test to read."""
    argv = ["loom", "project", str(root), "--offline", "-o", "-"]
    monkeypatch.setattr(sys, "argv", [*argv, "--creation-datetime", CREATED])
    assert __main__.main() == 0
    captured = capsys.readouterr()
    sys.stderr.write(captured.err)
    return captured.out


def library_sbom(
    root: Path,
    _monkeypatch: pytest.MonkeyPatch,
    _capsys: pytest.CaptureFixture[str],
) -> str:
    """:func:`~pitloom.assemble.generate_project_sbom` on *root*."""
    created = CreationMetadata(creation_datetime=CREATED)
    return generate_project_sbom(root, creation_metadata=created, offline=True)


def hatch_sbom(
    root: Path,
    monkeypatch: pytest.MonkeyPatch,
    _capsys: pytest.CaptureFixture[str],
) -> str:
    """The SBOM the Hatchling build hook stages for *root*'s wheel."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767225600")
    return hook_sbom(root)


def wheel_sbom(wheel: Path) -> str:
    """:func:`~pitloom.assemble.generate_wheel_sbom` on *wheel*."""
    created = CreationMetadata(creation_datetime=CREATED)
    return generate_wheel_sbom(wheel, creation_metadata=created, offline=True)


#: Every surface that reads a project directory.
PROJECT_SURFACES: dict[str, Surface] = {
    "cli": cli_sbom,
    "library": library_sbom,
    "hook": hatch_sbom,
}
#: The surfaces that read a ``setup.py`` project (the hook reads Hatchling's).
SETUPTOOLS_SURFACES: dict[str, Surface] = {
    "cli": cli_sbom,
    "library": library_sbom,
}


def graph(sbom: str) -> list[dict[str, Any]]:
    """The elements of *sbom*."""
    elements: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return elements


def main_package(sbom: str) -> dict[str, Any]:
    """The main package of *sbom*: the root element of its SBOM."""
    elements = graph(sbom)
    (root,) = (e["rootElement"][0] for e in elements if e["type"] == "software_Sbom")
    (package,) = (e for e in elements if e.get("spdxId") == root)
    return package


def of_type(sbom: str, kind: str) -> list[dict[str, Any]]:
    """The elements of *sbom* of the type *kind*."""
    return [e for e in graph(sbom) if e["type"] == kind]
