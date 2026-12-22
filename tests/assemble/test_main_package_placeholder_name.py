# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project name stated as the placeholder ``UNKNOWN`` names no project,
on every route: the package is the stand-in ``unknown`` with no PURL and
is looked up in no ID registry, as for a wheel or sdist that states none
(``pitloom.core.document.project_document_fields``).

See also: tests/assemble/_main_package_placeholders.py (the builders),
tests/test_sdist_unknown_identity_registry.py (the archive routes).
"""

from __future__ import annotations

import io
import sys
import tarfile
from pathlib import Path

import pytest

from pitloom import __main__
from pitloom.assemble import generate_project_sbom, project_document_id
from pitloom.core.creation import CreationMetadata
from tests.assemble._main_package_placeholders import (
    CREATED,
    PROJECT_SURFACES,
    SETUPTOOLS_SURFACES,
    Surface,
    cli_sbom,
    graph,
    main_package,
    wheel_sbom,
    write_pyproject,
    write_setup_py,
    write_wheel,
)

pytestmark = pytest.mark.platform

_DOCUMENT = "https://spdx.org/spdxdocs/unknown-"


def _identity(sbom: str) -> tuple[str, str | None, bool]:
    """The main package's name and PURL, and whether the document is
    named for the stand-in."""
    package = main_package(sbom)
    (document,) = (e for e in graph(sbom) if e["type"] == "SpdxDocument")
    return (
        package["name"],
        package.get("software_packageUrl"),
        document["spdxId"].startswith(_DOCUMENT),
    )


_STAND_IN = ("unknown", None, True)


@pytest.mark.parametrize("surface", PROJECT_SURFACES.values(), ids=PROJECT_SURFACES)
def test_a_pyproject_placeholder_name_is_the_stand_in(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: Surface,
) -> None:
    root = write_pyproject(
        tmp_path / "p", 'name = "UNKNOWN"\nversion = "1.0"\n', package="unknown"
    )
    assert _identity(surface(root, monkeypatch, capsys)) == _STAND_IN


@pytest.mark.parametrize(
    "surface", SETUPTOOLS_SURFACES.values(), ids=SETUPTOOLS_SURFACES
)
def test_a_setup_py_placeholder_name_is_the_stand_in(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: Surface,
) -> None:
    root = write_setup_py(tmp_path / "p", "name=' UNKNOWN ', version='1.0'")
    assert _identity(surface(root, monkeypatch, capsys)) == _STAND_IN


def test_a_setup_cfg_placeholder_name_is_the_stand_in(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / "p"
    root.mkdir()
    (root / "setup.cfg").write_bytes(b"[metadata]\nname = UNKNOWN\nversion = 1.0\n")
    assert _identity(cli_sbom(root, monkeypatch, capsys)) == _STAND_IN


def test_a_wheel_placeholder_name_is_the_stand_in(tmp_path: Path) -> None:
    """The archive route the project routes now match."""
    wheel = write_wheel(tmp_path, "Name: UNKNOWN\nVersion: 1.0", name="UNKNOWN")
    assert _identity(wheel_sbom(wheel)) == _STAND_IN


def test_a_real_name_keeps_its_purl(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Guard: ``unknown`` in lower case is a name as stated."""
    root = write_setup_py(tmp_path / "p", "name='unknown', version='1.0'")
    sbom = cli_sbom(root, monkeypatch, capsys)
    assert _identity(sbom) == ("unknown", "pkg:pypi/unknown@1.0", True)


def test_an_sdist_placeholder_name_is_the_stand_in(tmp_path: Path) -> None:
    """The sdist route, whose ``PKG-INFO`` states ``UNKNOWN``."""
    sdist = tmp_path / "UNKNOWN-1.0.tar.gz"
    with tarfile.open(sdist, "w:gz") as tar:
        for name, text in (
            ("PKG-INFO", b"Metadata-Version: 2.1\nName: UNKNOWN\nVersion: 1.0\n"),
            ("setup.py", b"from setuptools import setup\nsetup()\n"),
        ):
            info = tarfile.TarInfo(f"UNKNOWN-1.0/{name}")
            info.size, info.mtime = len(text), 0
            tar.addfile(info, io.BytesIO(text))
    created = CreationMetadata(creation_datetime=CREATED)
    sbom = generate_project_sbom(sdist, creation_metadata=created, offline=True)
    assert _identity(sbom)[:2] == _STAND_IN[:2]


def test_the_document_id_route_names_the_stand_in(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``loom fragment list``'s document id is the one the SBOM has."""
    root = write_setup_py(tmp_path / "p", "name='UNKNOWN', version='1.0'")
    (document,) = (
        e
        for e in graph(cli_sbom(root, monkeypatch, capsys))
        if e["type"] == "SpdxDocument"
    )
    assert project_document_id(root) == document["spdxId"]


def test_the_default_output_file_is_named_for_the_stand_in(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``loom project`` without ``-o`` names the file as the document names
    the package."""
    root = write_setup_py(tmp_path / "p", "name='UNKNOWN', version='1.0'")
    out = tmp_path / "out"
    out.mkdir()
    monkeypatch.chdir(out)
    argv = ["loom", "project", str(root), "--offline", "--creation-datetime", CREATED]
    monkeypatch.setattr(sys, "argv", argv)
    assert __main__.main() == 0
    capsys.readouterr()
    assert sorted(p.name for p in out.iterdir()) == ["unknown-1.0.spdx3.json"]
