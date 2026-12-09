# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project's version stated as the placeholder ``UNKNOWN`` on each
surface and reader that can meet it: no candidate, so another source's
version is written and no conflict is recorded (ruled 2026-12-09, step 8
Q15 C).

See also: ``tests/extract/project/test_conflict_records.py`` (the two
conflict sites, case by case), ``tests/core/test_placeholder_words.py``
(the table). The Hatchling hook cannot meet it: Hatchling refuses a
``[project].version`` that is no PEP 440 version, as the ``pyproject.toml``
reader does (:func:`test_pyproject_refuses_the_word`).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from hatchling.metadata.core import ProjectMetadata as HatchlingMetadata
from hatchling.plugin.manager import PluginManager

from pitloom import __main__
from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.extract.project import read_project
from pitloom.extract.project.pyproject import read_pyproject
from tests.assemble.conftest import _make_sdist
from tests.extract.project.test_setuptools_merge import write_project

pytestmark = pytest.mark.platform

_CREATED = "2026-01-01T00:00:00Z"


def _project(root: Path, py_version: str, egg_version: str | None = None) -> Path:
    """``setup.cfg`` stating ``1.0.0``, ``setup.py`` *py_version*, and an
    in-tree ``p.egg-info`` stating *egg_version* when given."""
    write_project(
        root, "[metadata]\nname = p\nversion = 1.0.0\n", f"version={py_version!r}"
    )
    if egg_version is not None:
        (root / "p.egg-info").mkdir()
        (root / "p.egg-info" / "PKG-INFO").write_bytes(
            f"Metadata-Version: 2.1\nName: p\nVersion: {egg_version}\n".encode()
        )
    return root


def _package_and_conflicts(sbom: str) -> tuple[list[object], dict[str, list[str]]]:
    """The version of each package ``p``, and the candidate values of each
    ``conflict`` statement by field."""
    graph = json.loads(sbom)["@graph"]
    versions = [
        element.get("software_packageVersion")
        for element in graph
        if element.get("type") == "software_Package" and element.get("name") == "p"
    ]
    conflicts = {}
    for element in graph:
        statement = json.loads(element.get("statement", "{}"))
        if statement.get("kind") == "conflict":
            values = [candidate["value"] for candidate in statement["candidates"]]
            conflicts[statement["field"]] = values
    return versions, conflicts


def test_the_cli_writes_the_real_version_and_no_conflict(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = _project(tmp_path, "UNKNOWN")
    argv = ["loom", "project", str(root), "--offline", "-o", "-"]
    monkeypatch.setattr(sys, "argv", [*argv, "--creation-datetime", _CREATED])
    assert __main__.main() == 0
    captured = capsys.readouterr()
    assert _package_and_conflicts(captured.out) == (["1.0.0"], {})
    # Silent: as built, owner to confirm (Q15 b).
    assert not captured.err


def test_the_library_lists_only_the_real_versions(tmp_path: Path) -> None:
    """Three sources: the conflict is between the two real versions."""
    root = _project(tmp_path, "UNKNOWN", "2.0.0")
    created = CreationMetadata(creation_datetime=_CREATED)
    sbom = generate_project_sbom(root, creation_metadata=created)
    assert _package_and_conflicts(sbom) == (
        ["1.0.0"],
        {"version": ["1.0.0", "2.0.0"]},
    )


@pytest.mark.parametrize(
    ("pkg_info", "manifest", "kept"),
    [
        ("UNKNOWN", "1.0.0", "1.0.0"),  # the manifest fills it in
        # alone: no version, as built, owner to confirm (Q15 a)
        ("UNKNOWN", "UNKNOWN", None),
        ("1.0.0", "UNKNOWN", "1.0.0"),
        (None, "UNKNOWN", None),  # no PKG-INFO: the manifest alone
    ],
    ids=["pkg-info", "both", "manifest", "manifest-alone"],
)
def test_an_sdist_placeholder_version_gives_way(
    pkg_info: str | None, manifest: str, kept: str | None, tmp_path: Path
) -> None:
    header = None
    if pkg_info is not None:
        header = f"Metadata-Version: 2.1\nName: demo\nVersion: {pkg_info}\n".encode()
    pyproject = f'[project]\nname = "demo"\nversion = "{manifest}"\n'.encode()
    sdist = _make_sdist(
        tmp_path, members={"PKG-INFO": header, "pyproject.toml": pyproject}
    )
    metadata = read_project(sdist, quiet=True)[0]
    assert metadata.version == kept
    assert ("version" in metadata.provenance) == (kept is not None)
    assert not metadata.field_conflicts


@pytest.mark.parametrize(
    ("stated", "kept"),
    # None: no version, as built, owner to confirm (Q15 a)
    [("UNKNOWN", None), (" UNKNOWN ", None), ("unknown", "unknown")],
    ids=["word", "spaces", "lower-case"],
)
def test_a_poetry_placeholder_version_is_not_stated(
    stated: str, kept: str | None, tmp_path: Path
) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_bytes(f'[tool.poetry]\nname = "p"\nversion = "{stated}"\n'.encode())
    metadata, _ = read_pyproject(pyproject)
    assert metadata.version == kept
    assert ("version" in metadata.provenance) == (kept is not None)


def test_pyproject_refuses_the_word(tmp_path: Path) -> None:
    """A ``[project].version`` is a PEP 440 version: the word never reaches
    a conflict from it (nor from the Hatchling hook, which refuses it as
    well)."""
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_bytes(b'[project]\nname = "p"\nversion = "UNKNOWN"\n')
    with pytest.raises(ValueError, match="invalid PEP 440 version"):
        read_pyproject(pyproject)
    config = {"project": {"name": "p", "version": "UNKNOWN"}}
    hatch = HatchlingMetadata(str(tmp_path), PluginManager(), config)
    with pytest.raises(ValueError, match="Invalid version"):
        _ = hatch.version
