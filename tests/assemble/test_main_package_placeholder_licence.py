# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project licence stated as a placeholder (``UNKNOWN``, ``NOASSERTION``)
gives way to the licence the project's own licence file states: that is
the declared licence, with no ``NOASSERTION`` beside it and one ``INFO:``
(``metadata-no-effect/placeholder``), as a dependency's placeholder gives
way to its own licence files. ``NONE`` is a statement: it stays declared
beside the file's licence.

See also: tests/assemble/_main_package_placeholders.py (the builders),
tests/assemble/test_deps_license_files.py (the dependency rule).
"""

from __future__ import annotations

import logging
import zipfile
from pathlib import Path

import pytest

from pitloom.core.creation import CreationMetadata
from pitloom.core.project import ProjectMetadata
from pitloom.embed import embed_wheel_sbom
from pitloom.extract._license import apply_in_package_license_files
from tests.assemble._main_package_placeholders import (
    CREATED,
    PROJECT_SURFACES,
    SETUPTOOLS_SURFACES,
    Surface,
    cli_sbom,
    graph,
    main_package,
    write_pyproject,
    write_setup_py,
    write_wheel,
)
from tests.assemble.conftest import _make_sdist

pytestmark = pytest.mark.platform

_CODE = "[metadata-no-effect/placeholder]"
_LINE = (
    "INFO: DIR={dir}: license: stated as the placeholder {value} in {stated_in}, "
    f"which states nothing; used {{used}}, read from {{file}} {_CODE}"
)


def _line(
    where: Path | str,
    value: str,
    file: str,
    used: str = "MIT",
    stated_in: str = "pyproject.toml",
) -> str:
    return _LINE.format(
        dir=where, value=repr(value), file=file, used=used, stated_in=stated_in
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


#: One licence, declared and concluded.
_DECLARED = {"hasDeclaredLicense": ["MIT"], "hasConcludedLicense": ["MIT"]}
_NO_ASSERTION = "expandedlicensing_NoAssertionLicense"
_NONE = "expandedlicensing_NoneLicense"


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
    assert _said(capsys.readouterr().err) == [_line(root, value, "LICENSE")]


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
    line = _line(root, "UNKNOWN", "LICENSE", stated_in="setup.py")
    assert _said(capsys.readouterr().err) == [line]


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
        _line(
            sdist, "UNKNOWN", "demo-1.0.tar.gz:LICENSE", stated_in="PKG-INFO"
        ).replace(f"DIR={sdist}", f"ARCHIVE='{sdist.name}'")
    ]


def test_none_is_a_statement_the_file_does_not_replace(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Guard: ``NONE`` stays declared beside the file's ``MIT``, which it
    contradicts, so nothing is concluded."""
    project = 'name = "demo"\nversion = "1.0"\nlicense = {text = "NONE"}\n'
    root = write_pyproject(tmp_path / "p", project)
    (root / "LICENSE").write_bytes(b"MIT\n")
    found = _licences(cli_sbom(root, monkeypatch, capsys))
    assert found == {"hasDeclaredLicense": [_NONE, "MIT"]}
    assert not _said(capsys.readouterr().err)


def test_the_line_is_said_once_per_project_file_and_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A project read twice in one process says it once; another project
    with the same file and value says it again, naming itself."""
    members = {"LICENSE": b"MIT\n"}
    with caplog.at_level(logging.INFO, logger="pitloom"):
        for value, project in (
            ("UNKNOWN", "one"),
            ("UNKNOWN", "one"),
            ("NOASSERTION", "one"),
            ("UNKNOWN", "two"),
        ):
            metadata = ProjectMetadata(name="demo", license_name=value)
            apply_in_package_license_files(metadata, members, project=project)
            assert metadata.license_name == "MIT\n"
    said = [r.getMessage() for r in caplog.records if "placeholder" in r.getMessage()]
    assert [line.split(", which", 1)[0] for line in said] == [
        "DIR=one: license: stated as the placeholder 'UNKNOWN' in the project metadata",
        "DIR=one: license: stated as the placeholder 'NOASSERTION' in the "
        "project metadata",
        "DIR=two: license: stated as the placeholder 'UNKNOWN' in the project metadata",
    ]


_CODEMETA_NOASSERTION = b'{"name": "demo", "license": "NOASSERTION"}'


def test_a_placeholder_file_is_passed_over_for_a_real_one(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A ``codemeta.json`` stating ``NOASSERTION`` neither gives way to
    nor hides the ``LICENSE`` that states MIT."""
    project = 'name = "demo"\nversion = "1.0"\nlicense = {text = "UNKNOWN"}\n'
    root = write_pyproject(tmp_path / "p", project)
    (root / "codemeta.json").write_bytes(_CODEMETA_NOASSERTION)
    (root / "LICENSE").write_bytes(b"MIT\n")
    assert _licences(cli_sbom(root, monkeypatch, capsys)) == _DECLARED
    assert _said(capsys.readouterr().err) == [_line(root, "UNKNOWN", "LICENSE")]


def test_a_placeholder_file_alone_says_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Placeholder against placeholder: the stated one stays, no line."""
    project = 'name = "demo"\nversion = "1.0"\nlicense = {text = "UNKNOWN"}\n'
    root = write_pyproject(tmp_path / "p", project)
    (root / "codemeta.json").write_bytes(_CODEMETA_NOASSERTION)
    found = _licences(cli_sbom(root, monkeypatch, capsys))
    assert found == {"hasDeclaredLicense": [_NO_ASSERTION]}
    assert not _said(capsys.readouterr().err)


def test_a_file_stating_none_is_a_claim(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Guard: a ``CITATION.cff`` stating ``NONE`` is a statement, so the
    placeholder gives way to it."""
    project = 'name = "demo"\nversion = "1.0"\nlicense = {text = "UNKNOWN"}\n'
    root = write_pyproject(tmp_path / "p", project)
    (root / "CITATION.cff").write_bytes(
        b"cff-version: 1.2.0\ntitle: demo\nmessage: x\nauthors:\n"
        b"  - name: A\nlicense: NONE\n"
    )
    found = _licences(cli_sbom(root, monkeypatch, capsys))
    assert found == {
        "hasDeclaredLicense": [_NONE],
        "hasConcludedLicense": [_NONE],
    }
    assert _said(capsys.readouterr().err) == [
        _line(root, "UNKNOWN", "CITATION.cff", used="NONE")
    ]


@pytest.mark.parametrize(
    ("stated", "found"),
    [
        pytest.param('license = "MIT"\n', _DECLARED, id="real"),
        pytest.param(
            'license = {text = "NONE"}\n',
            {"hasDeclaredLicense": [_NONE], "hasConcludedLicense": [_NONE]},
            id="none",
        ),
        # Guard: with nothing stated, the file's placeholder is all there is.
        pytest.param("", {"hasDeclaredLicense": [_NO_ASSERTION]}, id="silent"),
    ],
)
def test_a_placeholder_file_adds_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    stated: str,
    found: dict[str, list[str]],
) -> None:
    """A licence file stating only ``NOASSERTION`` neither declares a second
    licence nor keeps the stated one from being concluded."""
    root = write_pyproject(tmp_path / "p", f'name = "demo"\nversion = "1.0"\n{stated}')
    (root / "codemeta.json").write_bytes(_CODEMETA_NOASSERTION)
    assert _licences(cli_sbom(root, monkeypatch, capsys)) == found
    assert not _said(capsys.readouterr().err)


def test_a_placeholder_file_adds_nothing_on_embed(tmp_path: Path) -> None:
    """``embed-wheel --project-dir``: the same rule for the project's
    files beside the wheel's licence."""
    wheel = write_wheel(tmp_path, "Name: demo\nVersion: 1.0\nLicense: MIT")
    root = write_pyproject(tmp_path / "p", 'name = "demo"\nversion = "1.0"\n')
    (root / "codemeta.json").write_bytes(_CODEMETA_NOASSERTION)
    created = CreationMetadata(creation_datetime=CREATED)
    embed_wheel_sbom(wheel, project_dir=root, creation_metadata=created)
    with zipfile.ZipFile(wheel) as archive:
        (name,) = [n for n in archive.namelist() if "/sboms/" in n]
        sbom = archive.read(name).decode("utf-8")
    assert _licences(sbom) == _DECLARED


_POETRY_BACKEND = (
    '[build-system]\nrequires = ["poetry-core"]\n'
    'build-backend = "poetry.core.masonry.api"\n'
    '[project]\nname = "demo"\nversion = "1.0"\nlicense = {text = "%s"}\n'
    '[tool.poetry]\nlicense = "%s"\n'
)


@pytest.mark.parametrize(
    "surface", SETUPTOOLS_SURFACES.values(), ids=SETUPTOOLS_SURFACES
)
@pytest.mark.parametrize(
    "case",
    [
        pytest.param(("UNKNOWN", "MIT", "MIT"), id="placeholder-gives-way"),
        pytest.param(("UNKNOWN", "NONE", _NONE), id="to-none"),
        pytest.param(("MIT", "UNKNOWN", "MIT"), id="real-stays"),
    ],
)
def test_a_placeholder_licence_gives_way_to_tool_poetry(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: Surface,
    case: tuple[str, str, str],
) -> None:
    """poetry-core reads ``[tool.poetry]`` where ``[project]`` is silent:
    a ``[project]`` licence stated as the placeholder is silent."""
    root = tmp_path / "p"
    (root / "demo").mkdir(parents=True)
    (root / "demo" / "__init__.py").write_bytes(b"")
    project, poetry, declared = case
    text = _POETRY_BACKEND % (project, poetry)
    (root / "pyproject.toml").write_bytes(text.encode())
    licences = _licences(surface(root, monkeypatch, capsys))
    assert licences["hasDeclaredLicense"] == [declared]
