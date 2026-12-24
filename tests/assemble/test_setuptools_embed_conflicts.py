# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``embed-wheel --project-dir`` takes the authors of a setuptools project,
and with them what ``setup.py`` and ``setup.cfg`` disagree on in them.

See also: tests/extract/project/test_setuptools_text_conflicts.py.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from pitloom.embed import embed_wheel_sbom
from tests.assemble.conftest import _make_dummy_wheel
from tests.assemble.embed_surfaces_shared import run_cli
from tests.extract.project.test_setuptools_merge import write_project

pytestmark = pytest.mark.platform


@pytest.mark.parametrize("surface", ["cli", "library"])
def test_the_authors_conflict_comes_with_the_authors(
    surface: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = tmp_path / "proj"
    project.mkdir()
    write_project(
        project,
        "[metadata]\nname = demo\nauthor = Ann\ndescription = c\n",
        "author='Bob', description='p'",
    )
    wheel = _make_dummy_wheel(tmp_path / "dist", "demo")
    monkeypatch.chdir(tmp_path)
    if surface == "cli":
        run_cli(["embed-wheel", str(wheel), "--project-dir", str(project)], monkeypatch)
    else:
        embed_wheel_sbom(wheel, project_dir=project)

    with zipfile.ZipFile(wheel) as archive:
        (name,) = [n for n in archive.namelist() if n.endswith(".spdx3.json")]
        graph = json.loads(archive.read(name))["@graph"]
    statements = [json.loads(e.get("statement", "{}")) for e in graph]
    found = [
        (s["field"], s["rule"], [(c["value"], c["status"]) for c in s["candidate"]])
        for s in statements
        if s.get("kind") == "conflict"
    ]
    assert found == [
        (
            "author",
            {"author": "source-order"},
            [("Bob", "selected"), ("Ann", "passed-over")],
        )
    ]
