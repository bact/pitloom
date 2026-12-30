# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A project whose dependencies are installed in folders made for the test, and
what its SBOM has of them.

See also: tests/assemble/test_dep_misnamed.py.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from pitloom import generate_project_sbom


class Copy(NamedTuple):
    """An installed folder: its name, what its metadata states, and the
    directory it is in."""

    folder: str
    name: str
    version: str | None
    site: str = "site"


def install(tmp_path: Path, copy: Copy) -> None:
    info = tmp_path / copy.site / copy.folder
    info.mkdir(parents=True)
    text = f"Metadata-Version: 2.1\nName: {copy.name}\n"
    text += "" if copy.version is None else f"Version: {copy.version}\n"
    text += "License-Expression: MIT\nAuthor: Ann\nHome-page: https://example.com/x\n"
    file = "PKG-INFO" if copy.folder.endswith(".egg-info") else "METADATA"
    (info / file).write_bytes(text.encode())


def elements(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    needs: list[str],
    *copies: Copy,
    pins: str = "",
    lock: str = "",
) -> list[dict[str, Any]]:
    """The SBOM of a project that *needs* these, with *copies* installed, each
    directory on the search path in its first order."""
    for copy in copies:
        install(tmp_path, copy)
    for site in reversed(list(dict.fromkeys(copy.site for copy in copies))):
        monkeypatch.syspath_prepend(str(tmp_path / site))
    project = tmp_path / "p"
    project.mkdir()
    (project / "demo.py").write_text("", encoding="utf-8")
    (project / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n[project]\nname = "demo"\n'
        f'version = "1"\ndependencies = {json.dumps(needs)}\n',
        encoding="utf-8",
    )
    if pins:
        (project / "requirements.txt").write_text(pins, encoding="utf-8")
    if lock:
        (project / "pylock.toml").write_text(lock, encoding="utf-8")
    graph: list[dict[str, Any]] = json.loads(
        generate_project_sbom(project, offline=True)
    )["@graph"]
    return graph


def packages_of(graph: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        one["name"]: one
        for one in graph
        if one["type"] == "software_Package" and one["name"] != "demo"
    }


def versions_of(graph: list[dict[str, Any]]) -> dict[str, str | None]:
    return {
        name: one.get("software_packageVersion")
        for name, one in packages_of(graph).items()
    }


def records_of(graph: list[dict[str, Any]], name: str) -> list[dict[str, Any]]:
    subject = packages_of(graph)[name]["spdxId"]
    return [
        json.loads(one["statement"])
        for one in graph
        if one["type"] == "Annotation" and one["subject"] == subject
    ]


def notes_of(graph: list[dict[str, Any]], name: str) -> list[str]:
    """The note of each source outcome of *name*."""
    found = [
        one
        for record in records_of(graph, name)
        for one in record.get("source_outcome", ())
    ]
    assert all("| Outcome: failed | Reason: source-malformed |" in one for one in found)
    return [one.partition(" | Note: ")[2] for one in found]


def version_claim(graph: list[dict[str, Any]], name: str) -> dict[str, Any]:
    (fields,) = [r["field"] for r in records_of(graph, name) if "field" in r]
    claim: Any = fields["version"]
    found: dict[str, Any] = claim[0] if isinstance(claim, list) else claim
    return found
