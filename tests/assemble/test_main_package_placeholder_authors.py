# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An author's name or address stated as the placeholder ``UNKNOWN`` in a
structured author list (``[project].authors``, ``[tool.poetry].authors``)
states none, as in the free-text fields (the ``author`` and ``email`` rows
of ``pitloom.core.value_strength``): no Person named ``UNKNOWN``, no email
identifier ``UNKNOWN``, on every surface.

See also: tests/assemble/_main_package_placeholders.py (the builders),
tests/test_author_surfaces.py (the free-text fields).
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.creation import CreationMetadata
from pitloom.embed import embed_wheel_sbom
from tests.assemble._main_package_placeholders import (
    CREATED,
    PROJECT_SURFACES,
    SETUPTOOLS_SURFACES,
    Surface,
    cli_sbom,
    of_type,
    write_pyproject,
    write_wheel,
)
from tests.assemble.conftest import _make_sdist

pytestmark = pytest.mark.platform


def _people(sbom: str) -> list[tuple[str, list[str]]]:
    """Each Person as ``(name, [email identifiers])``."""
    return [
        (
            person["name"],
            [
                identifier["identifier"]
                for identifier in person.get("externalIdentifier", [])
                if identifier["externalIdentifierType"] == "email"
            ],
        )
        for person in of_type(sbom, "Person")
    ]


#: Names stated as the placeholder: every surface can meet them.
_NAMES: list[Any] = [
    pytest.param('[{name = "UNKNOWN"}]', [], id="name"),
    pytest.param(
        '[{name = "UNKNOWN", email = "ann@example.org"}, {name = " UNKNOWN "}]',
        [("ann@example.org", ["ann@example.org"])],
        id="name-with-address",
    ),
]
#: Addresses stated as the placeholder: Hatchling refuses ``UNKNOWN`` as
#: no address, so only the readers of ``pyproject.toml`` meet them.
_ADDRESSES: list[Any] = [
    pytest.param('[{name = "Ann", email = "UNKNOWN"}]', [("Ann", [])], id="email"),
    pytest.param(
        '[{name = " UNKNOWN ", email = "UNKNOWN"}, {name = "Bob"}]',
        [("Bob", [])],
        id="both-then-real",
    ),
]


def _surface_cases() -> list[Any]:
    """Each surface with each case it can meet."""
    return [
        pytest.param(surface, *case.values, id=f"{case.id}-{key}")
        for key, surface in PROJECT_SURFACES.items()
        for case in (_NAMES if key == "hook" else _NAMES + _ADDRESSES)
    ]


@pytest.mark.parametrize(("surface", "authors", "people"), _surface_cases())
def test_a_pyproject_placeholder_author_is_not_written(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: Surface,
    authors: str,
    people: list[tuple[str, list[str]]],
) -> None:
    project = f'name = "demo"\nversion = "1.0"\nauthors = {authors}\n'
    root = write_pyproject(tmp_path / "p", project)
    assert _people(surface(root, monkeypatch, capsys)) == people


_POETRY = (
    '[build-system]\nrequires = ["poetry-core"]\n'
    'build-backend = "poetry.core.masonry.api"\n'
    '[tool.poetry]\nname = "demo"\nversion = "1.0"\ndescription = ""\n'
    "authors = [%s]\n"
)


@pytest.mark.parametrize(
    "surface", SETUPTOOLS_SURFACES.values(), ids=SETUPTOOLS_SURFACES
)
@pytest.mark.parametrize(
    ("authors", "people"),
    [
        pytest.param('"UNKNOWN <UNKNOWN>"', [], id="both"),
        pytest.param('"UNKNOWN"', [], id="name"),
        pytest.param('"Ann <UNKNOWN>"', [("Ann", [])], id="email"),
    ],
)
def test_a_poetry_placeholder_author_is_not_written(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: Surface,
    authors: str,
    people: list[tuple[str, list[str]]],
) -> None:
    root = tmp_path / "p"
    (root / "demo").mkdir(parents=True)
    (root / "demo" / "__init__.py").write_bytes(b"")
    (root / "pyproject.toml").write_bytes((_POETRY % authors).encode())
    assert _people(surface(root, monkeypatch, capsys)) == people


def test_an_sdist_pyproject_placeholder_author_is_not_written(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """An sdist whose ``pyproject.toml`` declares the authors (which
    replace ``PKG-INFO``'s) reads them as the directory does."""
    pyproject = (
        '[project]\nname = "demo"\nversion = "1.0"\n'
        'authors = [{name = "UNKNOWN", email = "UNKNOWN"}, {name = "Bob"}]\n'
    )
    members: dict[str, bytes | None] = {"pyproject.toml": pyproject.encode()}
    sdist = _make_sdist(tmp_path, members=members)
    assert _people(cli_sbom(sdist, monkeypatch, capsys)) == [("Bob", [])]


_ANN = [("Ann", ["ann@example.org"])]
_PKG_INFO = (
    b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"
    b"Author: Ann\nAuthor-email: ann@example.org\n"
)


@pytest.mark.parametrize(
    ("pyproject", "people"),
    [
        pytest.param('[project]\nauthors = [{name = "UNKNOWN"}]\n', _ANN, id="project"),
        pytest.param('[tool.poetry]\nauthors = ["UNKNOWN"]\n', _ANN, id="poetry"),
        pytest.param(
            '[project]\nauthors = [{name = "UNKNOWN"}]\n'
            '[tool.poetry]\nauthors = ["Bob <bob@example.org>"]\n',
            [("Bob", ["bob@example.org"])],
            id="project-then-poetry",
        ),
        # Guard: an empty list states that there are none.
        pytest.param("[project]\nauthors = []\n", [], id="empty-list"),
    ],
)
def test_an_sdist_placeholder_author_list_gives_way_to_pkg_info(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    pyproject: str,
    people: list[tuple[str, list[str]]],
) -> None:
    """A declared list of placeholders only states nothing: the next
    source is read (``[tool.poetry]``, then ``PKG-INFO``)."""
    members: dict[str, bytes | None] = {
        "PKG-INFO": _PKG_INFO,
        "pyproject.toml": pyproject.encode(),
    }
    sdist = _make_sdist(tmp_path, members=members)
    assert _people(cli_sbom(sdist, monkeypatch, capsys)) == people


_POETRY_BACKEND = (
    '[build-system]\nrequires = ["poetry-core"]\n'
    'build-backend = "poetry.core.masonry.api"\n'
    '[project]\nname = "demo"\nversion = "1.0"\nauthors = %s\n'
    '[tool.poetry]\nauthors = ["Ann <ann@example.org>"]\n'
)


@pytest.mark.parametrize(
    "surface", SETUPTOOLS_SURFACES.values(), ids=SETUPTOOLS_SURFACES
)
@pytest.mark.parametrize(
    ("authors", "people"),
    [
        pytest.param('[{name = "UNKNOWN"}]', _ANN, id="placeholders"),
        pytest.param("[]", [], id="empty-list"),
    ],
)
def test_a_placeholder_author_list_gives_way_to_tool_poetry(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    surface: Surface,
    authors: str,
    people: list[tuple[str, list[str]]],
) -> None:
    """poetry-core reads ``[tool.poetry]`` where ``[project]`` is silent:
    a ``[project].authors`` of placeholders only is silent; ``[]`` is
    not."""
    root = tmp_path / "p"
    (root / "demo").mkdir(parents=True)
    (root / "demo" / "__init__.py").write_bytes(b"")
    (root / "pyproject.toml").write_bytes((_POETRY_BACKEND % authors).encode())
    assert _people(surface(root, monkeypatch, capsys)) == people


@pytest.mark.parametrize(
    ("authors", "people"),
    [
        pytest.param('[{name = "UNKNOWN"}]', _ANN, id="placeholders"),
        pytest.param('[{name = "Bob"}]', [("Bob", [])], id="real"),
    ],
)
def test_embed_keeps_the_wheel_authors_over_placeholders(
    tmp_path: Path, authors: str, people: list[tuple[str, list[str]]]
) -> None:
    """``embed-wheel --project-dir``: a project that declares only
    placeholder authors does not replace the wheel's."""
    wheel = write_wheel(
        tmp_path, "Name: demo\nVersion: 1.0\nAuthor-email: Ann <ann@example.org>"
    )
    project = f'name = "demo"\nversion = "1.0"\nauthors = {authors}\n'
    root = write_pyproject(tmp_path / "p", project)
    created = CreationMetadata(creation_datetime=CREATED)
    embed_wheel_sbom(wheel, project_dir=root, creation_metadata=created)
    with zipfile.ZipFile(wheel) as archive:
        (name,) = [n for n in archive.namelist() if "/sboms/" in n]
        assert _people(archive.read(name).decode("utf-8")) == people
