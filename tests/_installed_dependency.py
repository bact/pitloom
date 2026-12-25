# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A dependency installed as a build writes it, read by each route.

See also: tests/assemble/test_dependency_licences.py and
test_dependency_licences_pypi.py, which use it.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from pitloom.assemble import generate_project_sbom
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.project import ProjectMetadata
from tests._assembling import build_deployed
from tests._license_graph import graph_of, hook_metadata
from tests._license_graph import project_graph as graph_of_project
from tests._root_licence import graph_of_sbom

#: The dependency, and its headers.
DEP = "loomdep"
INFO = f"{DEP}-1.0.dist-info"
OSI = "Classifier: License :: OSI Approved :: "
BSD = f"{OSI}BSD License\n"
MIT = f"{OSI}MIT License\n"
LICENSE = "licenses/LICENSE"


def header_text(text: bytes) -> str:
    """*text* as a build writes it in a ``License`` header."""
    return "License: " + text.decode().replace("\n", "\n        ").rstrip() + "\n"


def install(root: Path, headers: str, files: Mapping[str, bytes]) -> Path:
    """An installed tree at *root* holding ``loomdep`` 1.0, whose
    ``METADATA`` adds *headers* and whose ``.dist-info`` holds *files*."""
    info = root / INFO
    listed = "".join(
        f"License-File: {name.removeprefix('licenses/')}\n"
        for name in files
        if name.startswith("licenses/")
    )
    members = {
        "METADATA": f"Metadata-Version: 2.4\nName: {DEP}\nVersion: 1.0\n"
        f"{headers}{listed}".encode(),
        **files,
    }
    for name, data in members.items():
        (info / name).parent.mkdir(parents=True, exist_ok=True)
        (info / name).write_bytes(data)
    record = "".join(f"{INFO}/{name},,\n" for name in [*members, "RECORD"])
    (info / "RECORD").write_bytes(record.encode())
    return root


def package_id(graph: list[dict[str, Any]], name: str = DEP) -> str:
    (package,) = [
        e["spdxId"]
        for e in graph
        if e["type"] == "software_Package" and e["name"] == name
    ]
    return str(package)


def demo_project(tmp: Path) -> Path:
    (tmp / "p" / "demo").mkdir(parents=True)
    (tmp / "p" / "demo" / "__init__.py").write_bytes(b"")
    (tmp / "p" / "pyproject.toml").write_bytes(
        b'[build-system]\nrequires = ["hatchling"]\n'
        b'build-backend = "hatchling.build"\n[project]\nname = "demo"\n'
        b'version = "1.0"\ndependencies = ["loomdep==1.0"]\n'
    )
    return tmp / "p"


def library_graph(tmp: Path, *, read_files: bool = False) -> list[dict[str, Any]]:
    sbom = generate_project_sbom(
        demo_project(tmp), offline=True, read_dependency_license_files=read_files
    )
    return graph_of_sbom(sbom)


def _hook(tmp: Path) -> list[dict[str, Any]]:
    return graph_of_project(hook_metadata(demo_project(tmp)))


def _env(_tmp: Path) -> list[dict[str, Any]]:
    doc = DocumentModel(
        project=ProjectMetadata(name="env", version="0"),
        creation_metadata=CreationMetadata(),
    )
    package = {"key": DEP, "package_name": DEP, "installed_version": "1.0"}
    return graph_of(build_deployed(doc, [{"package": package}], offline=True))


ROUTES: dict[str, Callable[[Path], list[dict[str, Any]]]] = {
    "library": library_graph,
    "hook": _hook,
    "env": _env,
}
