# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence of the main package when several sources of its metadata
state one: ``setup.py`` and ``setup.cfg``, an in-tree ``.egg-info``,
``[tool.poetry]``.

See also: :mod:`tests.assemble.test_root_licences` (one manifest and the
project's files, on every route).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pitloom.assemble import generate_project_sbom
from tests._root_licence import (
    MIT_TEXT,
    ROUTES,
    Said,
    Sources,
    graph_of_sbom,
    said,
    write_project,
)

pytestmark = pytest.mark.platform

_TROVE = "License :: OSI Approved :: "


def _folded(text: bytes) -> str:
    """*text* as a build writes it into a ``License`` header."""
    return "License: " + text.decode().replace("\n", "\n        ").rstrip() + "\n"


@pytest.mark.parametrize(
    ("file", "declared", "conflicts"),
    [
        (None, ["MIT"], [["ISC", "MIT"]]),
        (b"MIT\n", ["MIT"], [["ISC", "MIT"]]),
        (b"ISC\n", ["ISC", "MIT"], [["ISC", "MIT"]]),
        (b"0BSD\n", ["0BSD", "MIT"], [["0BSD", "ISC", "MIT"]]),
    ],
    ids=["no-file", "agrees", "agrees-with-the-other", "a-third"],
)
def test_sources_of_the_metadata_that_differ_conclude_nothing(
    tmp_path: Path, file: bytes | None, declared: list[str], conflicts: list[list[str]]
) -> None:
    """``setup.py`` and ``setup.cfg``: the first is declared, and one record
    lists every licence stated."""
    root = tmp_path / "demo"
    root.mkdir()
    (root / "setup.py").write_bytes(
        b"from setuptools import setup\nsetup(name='demo', license='MIT')\n"
    )
    (root / "setup.cfg").write_bytes(b"[metadata]\nname = demo\nlicense = ISC\n")
    if file is not None:
        (root / "LICENSE").write_bytes(file)
    found = said(graph_of_sbom(generate_project_sbom(root, offline=True)))
    assert found == Said(declared, [], None, conflicts)


def test_one_conflict_in_two_spellings_is_recorded_once(tmp_path: Path) -> None:
    root = tmp_path / "demo"
    root.mkdir()
    (root / "setup.py").write_bytes(
        b"from setuptools import setup\nsetup(name='demo', license='MIT License')\n"
    )
    (root / "setup.cfg").write_bytes(b"[metadata]\nlicense = Apache 2.0\n")
    (root / "LICENSE").write_bytes(b"Apache-2.0\n")
    found = said(graph_of_sbom(generate_project_sbom(root, offline=True)))
    assert found.concluded == [] and len(found.conflicts) == 1


@pytest.mark.parametrize(
    ("manifest", "installed", "concluded", "conflicts"),
    [
        ("GPL-3.0", "GPL-3.0-or-later", ["GPL-3.0-or-later"], 0),
        ("MIT", "Commercial", ["MIT"], 1),
        ("MIT", "Proprietary", [], 1),
        ("MIT", "ISC", [], 1),
    ],
    ids=["variant", "names-none", "proprietary", "differs"],
)
def test_installed_metadata_is_compared_as_an_sdists_is(
    tmp_path: Path, manifest: str, installed: str, concluded: list[str], conflicts: int
) -> None:
    sources = Sources(f'license = {{text = "{manifest}"}}\n')
    root = write_project(tmp_path / "demo", sources)
    (root / "demo.egg-info").mkdir()
    (root / "demo.egg-info" / "PKG-INFO").write_bytes(
        b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"
        + f"License: {installed}\n".encode()
    )
    found = said(graph_of_sbom(generate_project_sbom(root, offline=True)))
    assert (found.concluded, len(found.conflicts)) == (concluded, conflicts)


@pytest.mark.usefixtures("licenseid_db_path")
def test_the_folded_text_of_an_egg_info_is_the_manifests(tmp_path: Path) -> None:
    root = write_project(
        tmp_path / "demo",
        Sources('license = {file = "LICENSE"}\n', "", {"LICENSE": MIT_TEXT}),
    )
    (root / "demo.egg-info").mkdir()
    (root / "demo.egg-info" / "PKG-INFO").write_bytes(
        b"Metadata-Version: 2.1\nName: demo\nVersion: 1.0\n"
        + _folded(MIT_TEXT).encode()
    )
    found = said(graph_of_sbom(generate_project_sbom(root, offline=True)))
    assert found == Said(["MIT"], ["MIT"], "sole-statement", [])


@pytest.mark.parametrize("licence", ['license = "GPL-3.0"\n', ""])
def test_a_poetry_classifier_states_the_variant(tmp_path: Path, licence: str) -> None:
    root = tmp_path / "demo"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        f'[tool.poetry]\nname = "demo"\nversion = "1"\n{licence}classifiers = '
        '["License :: OSI Approved :: GNU General Public License v3 or later '
        '(GPLv3+)"]\n',
        encoding="utf-8",
    )
    found = said(graph_of_sbom(generate_project_sbom(root, offline=True)))
    assert found.concluded == ["GPL-3.0-or-later"]


@pytest.mark.parametrize("route", ROUTES)
def test_a_declared_licence_names_the_classifiers_left_out(
    route: str, tmp_path: Path
) -> None:
    """With none concluded, the note is on the expression; the classifier left
    out is passed over in the conflict."""
    table = f'license = "MIT"\nclassifiers = ["{_TROVE}ISC License (ISCL)"]\n'
    headers = f"License-Expression: MIT\nClassifier: {_TROVE}ISC License (ISCL)\n"
    sources = Sources(table, headers, {"LICENSE": b"Apache-2.0\n"})
    graph = ROUTES[route](tmp_path, sources)
    assert said(graph)[:2] == (["Apache-2.0", "MIT"], [])
    (record,) = [
        json.loads(e["statement"])["candidate"]
        for e in graph
        if '"conflict"' in e.get("statement", "")
    ]
    assert [(c["value"], c["status"]) for c in record] == [
        ("Apache-2.0", "coexisting"),
        ("MIT", "coexisting"),
        ("ISC", "passed-over"),
    ]
    assert "classifiers left out: ISC License (ISCL)" in json.dumps(graph)
