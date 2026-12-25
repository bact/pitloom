# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Projects with several models of one name, for the tests of what ``loom
enrich --project-dir`` names: test_model_in_project.py and
test_model_in_project_directories.py."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pitloom.assemble import (
    enrich_model,
    generate_project_sbom,
)
from pitloom.core.ai_metadata import AiModelFormat
from tests._model_fixtures import copy_directory_fixture

CARD = "---\ndatasets:\n- org/{}\n---\n"


def write_safetensors(path: Path, mark: str) -> None:
    header = json.dumps({"__metadata__": {"mark": mark}}).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(len(header).to_bytes(8, "little") + header)


def twin_project(root: Path, *folders: str) -> Path:
    """A project with a model ``m`` and its card in each of *folders*."""
    for folder in folders:
        write_safetensors(root / "demo" / folder / "m.safetensors", folder)
        card = root / "demo" / folder / "README.md"
        card.write_bytes(CARD.format(folder).encode())
    (root / "demo" / "__init__.py").write_bytes(b"")
    (root / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        b'[project]\nname = "demo"\nversion = "1.0"\n'
    )
    return root


def model_ids(project: Path, **options: Any) -> dict[str, str]:
    """Each model's id in the project's SBOM, by the path of its file; the
    registry stays without the ids the run adds."""
    registry = options.get("id_registry")
    before = registry.read_bytes() if registry else b""
    graph = json.loads(generate_project_sbom(project, **options))["@graph"]
    if registry:
        registry.write_bytes(before)
    held = {e["spdxId"]: e for e in graph if "spdxId" in e}
    return {
        held[to]["name"]: held[e["from"]]["spdxId"]
        for e in graph
        if e["type"] == "Relationship"
        and held.get(e["from"], {}).get("type") == "ai_AIPackage"
        for to in e["to"]
        if held.get(to, {}).get("type") == "software_File"
    }


def subject_of(model: Path, project: Path, **options: Any) -> str:
    """The id a fragment of *model* is about."""
    graph = json.loads(enrich_model(model, project_target=project, **options))["@graph"]
    (subject,) = {
        e["subject"]
        for e in graph
        if e["type"] == "Annotation" and '"enrichment"' in e["statement"]
    }
    return str(subject)


def copy_package(folder: Path) -> Path:
    package = copy_directory_fixture(AiModelFormat.COREML_PACKAGE, folder)
    (folder / "README.md").write_bytes(CARD.format("package").encode())
    return package
