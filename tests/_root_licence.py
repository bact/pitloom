# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One project's licence sources on each route that writes the main package:
a directory, the Hatchling hook, an sdist, and a wheel embedded with its
project directory; and what the SBOM then says of the package's licence.

See also: tests/_license_graph.py (licence elements of a graph) and
tests/assemble/test_root_licences.py (the rules).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Any, NamedTuple

from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.core.config import PitloomConfig
from pitloom.embed import embed_wheel_sbom
from tests._license_graph import (
    LICENSE_TYPES,
    hook_metadata,
    license_value,
    project_graph,
    text_behind,
)
from tests._raw_archive import write_raw_tar, write_raw_zip
from tests.provenance_helpers import conclusion_rules, licence_claims

_TEXTS = Path(__file__).resolve().parent / "fixtures" / "license-texts"
#: Whole licence texts, as released packages hold them.
MIT_TEXT = (_TEXTS / "attrs-26.1.0-LICENSE").read_bytes()
LGPL3_TEXT = (_TEXTS / "fickling-0.1.13-LICENSE").read_bytes()
LGPL_TEXT = (_TEXTS / "astroid-4.3.2-LICENSE").read_bytes()
APACHE_TEXT = (Path(__file__).resolve().parents[1] / "LICENSE").read_bytes()

_HEAD = b"Metadata-Version: 2.4\nName: demo\nVersion: 1.0\n"
_PYPROJECT = (
    '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
    '[project]\nname = "demo"\nversion = "1.0"\n'
)
#: The metadata folder of the wheel.
DIST_INFO = "demo-1.0.dist-info"
_NO_FILES: Mapping[str, bytes] = MappingProxyType({})


class Sources(NamedTuple):
    """The licence sources of a project: the lines its ``[project]`` table
    adds, the headers a build writes for them, and its own files."""

    table: str = ""
    headers: str = ""
    files: Mapping[str, bytes] = _NO_FILES


#: Who states, and where, the licence Pitloom concludes.
_OWN_CONCLUSION = ("sbom-tool", "license_concluded")


class Said(NamedTuple):
    """The main package's licences in an SBOM: each one declared, sorted;
    each one concluded; the ``Rule`` of the claim of Pitloom's conclusion;
    the values of each conflict record, sorted, but for that conclusion."""

    declared: list[str]
    concluded: list[str]
    rule: str | None
    conflicts: list[list[str]]


def write_project(root: Path, sources: Sources) -> Path:
    """The project directory of *sources* at *root*."""
    (root / "demo").mkdir(parents=True)
    (root / "demo" / "__init__.py").write_bytes(b"")
    (root / "pyproject.toml").write_bytes((_PYPROJECT + sources.table).encode())
    for name, data in sources.files.items():
        (root / name).parent.mkdir(exist_ok=True)
        (root / name).write_bytes(data)
    return root


def graph_of_sbom(sbom: str) -> list[dict[str, Any]]:
    """The ``@graph`` of the SBOM text *sbom*."""
    graph: list[dict[str, Any]] = json.loads(sbom)["@graph"]
    return graph


def _directory(tmp: Path, sources: Sources) -> list[dict[str, Any]]:
    root = write_project(tmp / "d", sources)
    return graph_of_sbom(generate_project_sbom(root, offline=True))


def _hook(tmp: Path, sources: Sources) -> list[dict[str, Any]]:
    return project_graph(hook_metadata(write_project(tmp / "d", sources)))


def _sdist(tmp: Path, sources: Sources) -> list[dict[str, Any]]:
    members = {f"demo-1.0/{name}": data for name, data in sources.files.items()}
    members["demo-1.0/PKG-INFO"] = _HEAD + sources.headers.encode()
    members["demo-1.0/pyproject.toml"] = (_PYPROJECT + sources.table).encode()
    path = write_raw_tar(tmp / "demo-1.0.tar.gz", members)
    return graph_of_sbom(generate_project_sbom(path, offline=True))


def write_wheel(
    tmp: Path, headers: str, files: Mapping[str, bytes] = _NO_FILES
) -> Path:
    """A wheel whose ``METADATA`` adds *headers*, with the licence *files*."""
    info = DIST_INFO
    members = {
        "demo/__init__.py": b"",
        f"{info}/METADATA": _HEAD + headers.encode(),
        f"{info}/WHEEL": b"Wheel-Version: 1.0\nTag: py3-none-any\n",
        f"{info}/RECORD": b"",
        **{f"{info}/licenses/{name}": data for name, data in files.items()},
    }
    return write_raw_zip(tmp / "demo-1.0-py3-none-any.whl", members)


def _embed(tmp: Path, sources: Sources) -> list[dict[str, Any]]:
    root = write_project(tmp / "d", sources)
    wheel = write_wheel(tmp, sources.headers)
    config = PitloomConfig(offline=True)
    return graph_of_sbom(
        embed_wheel_sbom(wheel, project_dir=root, pitloom_config=config)[2]
    )


def _wheel(tmp: Path, sources: Sources) -> list[dict[str, Any]]:
    wheel = write_wheel(tmp, sources.headers, sources.files)
    return graph_of_sbom(generate_wheel_sbom(wheel, offline=True))


#: The archive that a line or a record names a file in, by route.
ARCHIVES = {"sdist": "demo-1.0.tar.gz", "wheel": "demo-1.0-py3-none-any.whl"}

ROUTES: dict[str, Callable[[Path, Sources], list[dict[str, Any]]]] = {
    "directory": _directory,
    "hook": _hook,
    "sdist": _sdist,
    "embed-wheel": _embed,
    "wheel": _wheel,
}


def folded(text: bytes) -> str:
    """*text* as a ``License`` header holds it."""
    return "License: " + "\n        ".join(text.decode().split("\n")) + "\n"


def main_package(graph: list[dict[str, Any]]) -> str:
    """The id of the main package of *graph*."""
    (sbom,) = [e for e in graph if e["type"] == "software_Sbom"]
    (root,) = sbom["rootElement"]
    return str(root)


def _linked(graph: list[dict[str, Any]], subject: str) -> dict[str, list[str]]:
    """The values *subject* is related to, by relationship type."""
    by_id = {e["spdxId"]: e for e in graph if e.get("type") in LICENSE_TYPES}
    linked: dict[str, list[str]] = {}
    for rel in graph:
        if rel["type"] == "Relationship" and rel["from"] == subject:
            for target in rel["to"]:
                element = by_id.get(target)
                value = (
                    target
                    if element is None
                    else str(license_value(text_behind(by_id, element)))
                )
                linked.setdefault(rel["relationshipType"], []).append(value)
    return linked


def said(graph: list[dict[str, Any]], package: str | None = None) -> Said:
    """What *graph* says of the licence of *package* (default: the main
    package)."""
    subject = package or main_package(graph)
    linked = _linked(graph, subject)
    rules = conclusion_rules(licence_claims(graph, subject))
    conflicts = []
    for note in graph:
        if note["type"] == "Annotation" and note["subject"] == subject:
            if not note["statement"].startswith("{"):
                continue  # not Pitloom's
            statement = json.loads(note["statement"])
            if statement.get("kind") == "conflict":
                conflicts.append(
                    sorted(
                        side["value"]
                        for side in statement["candidate"]
                        if (side["asserter"], side.get("slot")) != _OWN_CONCLUSION
                    )
                )
    return Said(
        sorted(linked.get("hasDeclaredLicense", [])),
        sorted(linked.get("hasConcludedLicense", [])),
        rules[0] if rules else None,
        conflicts,
    )
