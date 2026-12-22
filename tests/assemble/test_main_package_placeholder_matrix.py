# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every pair of sources that can each state a project's name, version,
author, e-mail, URL or licence, with the placeholder ``UNKNOWN`` in one
and a real value in the other, in each direction: the real value is the
one written (value-strength.md, "Source pairs").

See also: tests/assemble/test_main_package_placeholder_urls.py,
tests/assemble/test_main_package_placeholder_authors.py and
tests/assemble/test_main_package_placeholder_licence.py (every surface
of the pairs whose rule changed), tests/assemble/_main_package_placeholders.py.
"""

from __future__ import annotations

import io
import tarfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
from tests.assemble._main_package_placeholders import (
    CREATED,
    graph,
    main_package,
    of_type,
)

pytestmark = pytest.mark.platform

_R = "https://example.org/h"
_S = "https://example.org/s"
_U = "UNKNOWN"


def _py(keywords: str) -> str:
    return f"from setuptools import setup\nsetup({keywords})\n"


def _cfg(options: str) -> str:
    return f"[metadata]\n{options}\n"


def _setup(py: str, cfg: str) -> dict[str, str]:
    return {"setup.py": _py(py), "setup.cfg": _cfg(cfg)}


_NV = "name='demo', version='1.0', "


def _poetry(project: str, poetry: str, tail: str = "") -> dict[str, str]:
    """A poetry-core project: ``[project]``, ``[tool.poetry]``, *tail*."""
    return {
        "pyproject.toml": '[build-system]\nrequires = ["poetry-core"]\n'
        'build-backend = "poetry.core.masonry.api"\n'
        f'[project]\nname = "demo"\nversion = "1.0"\n{project}\n'
        f"[tool.poetry]\n{poetry}\n{tail}"
    }


_PKG = "Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"
_PJ = '[project]\nname = "demo"\n'


def _egg(project: str, egg: str) -> dict[str, str]:
    """A setuptools project with an in-tree ``.egg-info``."""
    return {
        "pyproject.toml": '[build-system]\nrequires = ["setuptools"]\n'
        'build-backend = "setuptools.build_meta"\n'
        f'[project]\nname = "demo"\nversion = "1.0"\n{project}\n',
        "demo.egg-info/PKG-INFO": _PKG + egg,
    }


#: (kind, files, what the cell checks, the value written).
_CELLS: list[Any] = [
    # setup.py against setup.cfg.
    *(
        pytest.param("dir", files, what, value, id=f"setup-{key}")
        for key, files, what, value in [
            (
                "name-py",
                _setup("name='UNKNOWN', version='1.0'", "name = demo"),
                "name",
                "demo",
            ),
            (
                "name-cfg",
                _setup("name='demo', version='1.0'", "name = UNKNOWN"),
                "name",
                "demo",
            ),
            (
                "version-py",
                _setup("name='demo', version='UNKNOWN'", "version = 1.0"),
                "software_packageVersion",
                "1.0",
            ),
            (
                "version-cfg",
                _setup("name='demo', version='1.0'", "version = UNKNOWN"),
                "software_packageVersion",
                "1.0",
            ),
            (
                "author-py",
                _setup(_NV + "author='UNKNOWN'", "author = Ann"),
                "people",
                ["Ann"],
            ),
            (
                "author-cfg",
                _setup(_NV + "author='Ann'", "author = UNKNOWN"),
                "people",
                ["Ann"],
            ),
            (
                "email-py",
                _setup(
                    _NV + "author='Ann', author_email='UNKNOWN'",
                    "author_email = a@example.org",
                ),
                "email",
                ["a@example.org"],
            ),
            (
                "email-cfg",
                _setup(
                    _NV + "author='Ann', author_email='a@example.org'",
                    "author_email = UNKNOWN",
                ),
                "email",
                ["a@example.org"],
            ),
            (
                "url-py",
                _setup(_NV + "url='UNKNOWN'", f"url = {_R}"),
                "software_homePage",
                _R,
            ),
            (
                "url-cfg",
                _setup(_NV + f"url='{_R}'", "url = UNKNOWN"),
                "software_homePage",
                _R,
            ),
            (
                "label-py",
                _setup(
                    _NV + "project_urls={'Source': 'UNKNOWN'}",
                    f"project_urls =\n    Source = {_S}",
                ),
                "software_downloadLocation",
                _S,
            ),
            (
                "label-cfg",
                _setup(
                    _NV + f"project_urls={{'Source': '{_S}'}}",
                    "project_urls =\n    Source = UNKNOWN",
                ),
                "software_downloadLocation",
                _S,
            ),
            (
                "licence-py",
                _setup(_NV + "license='UNKNOWN'", "license = MIT"),
                "licence",
                ["MIT"],
            ),
            (
                "licence-cfg",
                _setup(_NV + "license='MIT'", "license = UNKNOWN"),
                "licence",
                ["MIT"],
            ),
            (
                "url-keyword",
                {
                    "setup.py": _py(
                        _NV + f"url='UNKNOWN', project_urls={{'Homepage': '{_R}'}}"
                    )
                },
                "software_homePage",
                _R,
            ),
            (
                "homepage-label",
                {
                    "setup.py": _py(
                        _NV + f"url='{_R}', project_urls={{'Homepage': 'UNKNOWN'}}"
                    )
                },
                "software_homePage",
                _R,
            ),
        ]
    ),
    # [project] against [tool.poetry], under poetry-core.
    *(
        pytest.param("dir", files, what, value, id=f"poetry-{key}")
        for key, files, what, value in [
            (
                "authors-project",
                _poetry('authors = [{name = "UNKNOWN"}]', 'authors = ["Ann"]'),
                "people",
                ["Ann"],
            ),
            (
                "authors-poetry",
                _poetry('authors = [{name = "Ann"}]', 'authors = ["UNKNOWN"]'),
                "people",
                ["Ann"],
            ),
            (
                "url-project",
                _poetry(
                    "", f'homepage = "{_R}"', '[project.urls]\nHomepage = "UNKNOWN"\n'
                ),
                "software_homePage",
                _R,
            ),
            (
                "url-poetry",
                _poetry(
                    "", 'homepage = "UNKNOWN"', f'[project.urls]\nHomepage = "{_R}"\n'
                ),
                "software_homePage",
                _R,
            ),
            (
                "licence-project",
                _poetry('license = {text = "UNKNOWN"}', 'license = "MIT"'),
                "licence",
                ["MIT"],
            ),
            (
                "licence-poetry",
                _poetry('license = {text = "MIT"}', 'license = "UNKNOWN"'),
                "licence",
                ["MIT"],
            ),
        ]
    ),
    # An sdist's PKG-INFO against its pyproject.toml.
    *(
        pytest.param("sdist", files, what, value, id=f"sdist-{key}")
        for key, files, what, value in [
            (
                "name-pkg",
                {"PKG-INFO": _PKG.replace("demo", _U), "pyproject.toml": _PJ},
                "name",
                "demo",
            ),
            (
                "name-pyproject",
                {"PKG-INFO": _PKG, "pyproject.toml": _PJ.replace("demo", _U)},
                "name",
                "demo",
            ),
            (
                "version-pkg",
                {
                    "PKG-INFO": _PKG.replace("1.0", _U),
                    "pyproject.toml": _PJ + 'version = "1.0"\n',
                },
                "software_packageVersion",
                "1.0",
            ),
            (
                "version-pyproject",
                {"PKG-INFO": _PKG, "pyproject.toml": _PJ + 'version = "UNKNOWN"\n'},
                "software_packageVersion",
                "1.0",
            ),
            (
                "author-pkg",
                {
                    "PKG-INFO": _PKG + "Author: UNKNOWN\n",
                    "pyproject.toml": _PJ + 'authors = [{name = "Ann"}]\n',
                },
                "people",
                ["Ann"],
            ),
            (
                "author-pyproject",
                {
                    "PKG-INFO": _PKG + "Author: Ann\n",
                    "pyproject.toml": _PJ + 'authors = [{name = "UNKNOWN"}]\n',
                },
                "people",
                ["Ann"],
            ),
            (
                "email-pkg",
                {
                    "PKG-INFO": _PKG + "Author-email: UNKNOWN\n",
                    "pyproject.toml": _PJ + 'authors = [{email = "a@example.org"}]\n',
                },
                "email",
                ["a@example.org"],
            ),
            (
                "email-pyproject",
                {
                    "PKG-INFO": _PKG + "Author-email: a@example.org\n",
                    "pyproject.toml": _PJ + 'authors = [{email = "UNKNOWN"}]\n',
                },
                "email",
                ["a@example.org"],
            ),
            (
                "url-pkg",
                {
                    "PKG-INFO": _PKG + "Project-URL: Homepage, UNKNOWN\n",
                    "pyproject.toml": _PJ + f'[project.urls]\nHomepage = "{_R}"\n',
                },
                "software_homePage",
                _R,
            ),
            (
                "url-pyproject",
                {
                    "PKG-INFO": _PKG + f"Project-URL: Homepage, {_R}\n",
                    "pyproject.toml": _PJ + '[project.urls]\nHomepage = "UNKNOWN"\n',
                },
                "software_homePage",
                _R,
            ),
        ]
    ),
    # Declared metadata against an in-tree .egg-info.
    *(
        pytest.param("dir", files, what, value, id=f"egg-{key}")
        for key, files, what, value in [
            (
                "url-declared",
                _egg(
                    '[project.urls]\nHomepage = "UNKNOWN"',
                    f"Project-URL: Homepage, {_R}\n",
                ),
                "software_homePage",
                _R,
            ),
            (
                "url-egg",
                _egg(
                    f'[project.urls]\nHomepage = "{_R}"',
                    "Project-URL: Homepage, UNKNOWN\n",
                ),
                "software_homePage",
                _R,
            ),
            (
                "licence-declared",
                _egg('license = {text = "UNKNOWN"}', "License: MIT\n"),
                "licence",
                ["MIT"],
            ),
            (
                "licence-egg",
                _egg('license = {text = "MIT"}', "License: UNKNOWN\n"),
                "licence",
                ["MIT"],
            ),
        ]
    ),
]


def _get(sbom: str, what: str) -> Any:
    """The one value of *sbom*'s main package a cell checks."""
    package = main_package(sbom)
    if what == "people":
        return [person["name"] for person in of_type(sbom, "Person")]
    if what == "email":
        return [
            identifier["identifier"]
            for person in of_type(sbom, "Person")
            for identifier in person.get("externalIdentifier", [])
        ]
    if what == "licence":
        named = {e.get("spdxId"): e for e in graph(sbom)}
        return [
            named[target]["simplelicensing_licenseExpression"]
            for e in graph(sbom)
            if e["type"] == "Relationship"
            and e["from"] == package["spdxId"]
            and e["relationshipType"] == "hasDeclaredLicense"
            for target in e["to"]
        ]
    return package.get(what)


def _write(tmp_path: Path, kind: str, files: dict[str, str]) -> Path:
    """*files* as a project directory, or as an sdist's members."""
    if kind == "sdist":
        sdist = tmp_path / "demo-1.0.tar.gz"
        with tarfile.open(sdist, "w:gz") as archive:
            for name, text in files.items():
                info = tarfile.TarInfo(f"demo-1.0/{name}")
                info.size = len(text.encode())
                archive.addfile(info, io.BytesIO(text.encode()))
        return sdist
    root = tmp_path / "p"
    for name, text in {"demo/__init__.py": "", **files}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(text.encode())
    return root


@pytest.mark.parametrize(("kind", "files", "what", "value"), _CELLS)
def test_the_real_value_of_a_pair_is_written(
    tmp_path: Path, kind: str, files: dict[str, str], what: str, value: Any
) -> None:
    assert any(_U in text for text in files.values())  # guard: a placeholder
    created = CreationMetadata(creation_datetime=CREATED)
    target = _write(tmp_path, kind, files)
    sbom = generate_project_sbom(target, creation_metadata=created, offline=True)
    assert _get(sbom, what) == value
