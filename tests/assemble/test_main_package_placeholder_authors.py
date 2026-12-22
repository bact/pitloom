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

from pathlib import Path
from typing import Any

import pytest

from tests.assemble._main_package_placeholders import (
    PROJECT_SURFACES,
    SETUPTOOLS_SURFACES,
    Surface,
    cli_sbom,
    of_type,
    write_pyproject,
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

