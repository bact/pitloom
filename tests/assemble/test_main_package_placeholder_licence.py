# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project licence stated as a placeholder (``UNKNOWN``, ``NOASSERTION``)
gives way to the licence the project's own licence file states: that is
the declared licence, with no ``NOASSERTION`` beside it and one ``INFO:``
(``metadata-no-effect/placeholder``), as a dependency's placeholder gives
way to its own licence files. ``NONE`` is a statement: the file stays the
concluded second opinion.

See also: tests/assemble/_main_package_placeholders.py (the builders),
tests/assemble/test_deps_license_files.py (the dependency rule).
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core.project import ProjectMetadata
from pitloom.extract._license import apply_in_package_license_files
from tests.assemble._main_package_placeholders import (
    PROJECT_SURFACES,
    SETUPTOOLS_SURFACES,
    Surface,
    cli_sbom,
    graph,
    main_package,
    write_pyproject,
    write_setup_py,
)
from tests.assemble.conftest import _make_sdist

pytestmark = pytest.mark.platform

_CODE = "[metadata-no-effect/placeholder]"
_LINE = (
    "INFO: LICENSE={value}: stated as a placeholder, which states nothing; "
    f"used MIT, read from {{file}} {_CODE}"
)


def _licences(sbom: str) -> dict[str, list[str]]:
    """The main package's licence relationships: each type to the
    expressions (or the individual licence) it points to."""
    package = main_package(sbom)["spdxId"]
    named = {
        e["spdxId"]: e["simplelicensing_licenseExpression"]
        for e in graph(sbom)
        if "simplelicensing_licenseExpression" in e
    }
    found: dict[str, list[str]] = {}
    for e in graph(sbom):
        if e["type"] == "Relationship" and e["from"] == package:
            if e["relationshipType"].endswith("License"):
                targets = [named.get(t, t) for t in e["to"]]
                found.setdefault(e["relationshipType"], []).extend(targets)
    return found


_DECLARED = {"hasDeclaredLicense": ["MIT"]}


def _said(err: str) -> list[str]:
    return [line for line in err.splitlines() if _CODE in line]


@pytest.mark.parametrize("surface", PROJECT_SURFACES.values(), ids=PROJECT_SURFACES)
@pytest.mark.parametrize("value", ["UNKNOWN", "noassertion"])
def test_a_pyproject_placeholder_licence_gives_way_to_the_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: Surface,
    value: str,
) -> None:
    project = f'name = "demo"\nversion = "1.0"\nlicense = {{text = "{value}"}}\n'
    root = write_pyproject(tmp_path / "p", project)
    (root / "LICENSE").write_bytes(b"MIT\n")
    assert _licences(surface(root, monkeypatch, capsys)) == _DECLARED
    assert _said(capsys.readouterr().err) == [
        _LINE.format(value=repr(value), file="LICENSE")
    ]


@pytest.mark.parametrize(
    "surface", SETUPTOOLS_SURFACES.values(), ids=SETUPTOOLS_SURFACES
)
def test_a_setup_py_placeholder_licence_gives_way_to_the_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: Surface,
) -> None:
    root = write_setup_py(
        tmp_path / "p", "name='demo', version='1.0', license='UNKNOWN'"
    )
    (root / "LICENSE").write_bytes(b"MIT\n")
    assert _licences(surface(root, monkeypatch, capsys)) == _DECLARED


def test_an_sdist_placeholder_licence_gives_way_to_its_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    members: dict[str, bytes | None] = {
        "PKG-INFO": b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"
        b"License: UNKNOWN\n",
        "pyproject.toml": None,
        "LICENSE": b"MIT\n",
    }
    sdist = _make_sdist(tmp_path, members=members)
    assert _licences(cli_sbom(sdist, monkeypatch, capsys)) == _DECLARED
    assert _said(capsys.readouterr().err) == [
        # The archive as the SBOM names it: by its name and version.
        _LINE.format(value="'UNKNOWN'", file="demo-1.0.tar.gz:LICENSE")
    ]


def test_none_is_a_statement_the_file_does_not_replace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Guard: ``NONE`` stays declared; the file is the concluded licence."""
    project = 'name = "demo"\nversion = "1.0"\nlicense = {text = "NONE"}\n'
    root = write_pyproject(tmp_path / "p", project)
    (root / "LICENSE").write_bytes(b"MIT\n")
    found = _licences(cli_sbom(root, monkeypatch, capsys))
    assert found["hasConcludedLicense"] == ["MIT"]
    assert "MIT" not in found["hasDeclaredLicense"]
    assert not _said(capsys.readouterr().err)


def test_the_line_is_said_once_per_file_and_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A project read twice in one process says it once."""
    members = {"LICENSE": b"MIT\n"}
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for value in ("UNKNOWN", "UNKNOWN", "NOASSERTION"):
            metadata = ProjectMetadata(name="demo", license_name=value)
            apply_in_package_license_files(metadata, members, "once-test.tar.gz")
            assert metadata.license_name == "MIT\n"
    said = [r.getMessage() for r in caplog.records if "placeholder" in r.getMessage()]
    assert [line.split(":", 1)[0] for line in said] == [
        "LICENSE='UNKNOWN'",
        "LICENSE='NOASSERTION'",
    ]
