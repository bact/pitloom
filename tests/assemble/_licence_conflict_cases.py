# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The projects, callers and installed packages whose licence conflicts the
tests of one licence conflict record are about, each built into an SBOM.

See also: _licence_conflict_records.py (the record wanted, and the
comparison) and tests/_root_licence.py (the routes).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any, NamedTuple

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.core import claim as cm
from pitloom.core.project import ProjectMetadata
from pitloom.extract.project import read_project
from tests import _installed_dependency as dep
from tests._license_graph import project_graph
from tests._root_licence import ROUTES, Sources, main_package, said, write_project
from tests.assemble._licence_conflict_records import Wanted, missing

Graph = list[dict[str, Any]]
Build = Callable[[Path], Graph]

TROVE = "License :: OSI Approved :: "
APACHE = "Apache Software License"
SOLE = cm.CONCLUSION_SOLE_STATEMENT
#: The label each route gives the licence field of the project's metadata.
LABELS = {
    "directory": "pyproject.toml",
    "hook": "Hatchling build backend",
    "sdist": "PKG-INFO",
    "embed-wheel": "METADATA",
}


class Case(NamedTuple):
    """An input, what is declared and concluded of it (sorted), and the
    record wanted."""

    build: Build
    declared: list[str]
    concluded: list[str]
    wanted: Wanted | None
    #: The dependency it is of; ``None``: the main package.
    package: str | None = None


def on_route(name: str, table: str, headers: str = "", **files: bytes) -> Build:
    """The project whose ``[project]`` table adds *table*, on route *name*;
    a build writes *headers* for it."""
    return lambda tmp: ROUTES[name](tmp, Sources(table, headers, files))


def in_directory(files: Mapping[str, str]) -> Build:
    """A directory of *files*."""

    def build(tmp: Path) -> Graph:
        for name, text in files.items():
            (tmp / name).parent.mkdir(exist_ok=True)
            (tmp / name).write_bytes(text.encode())
        graph: Graph = json.loads(generate_project_sbom(tmp, offline=True))["@graph"]
        return graph

    return build


def with_setup_py(py: str, cfg: str, **files: str) -> Build:
    """``setup.py`` with the arguments *py*, ``setup.cfg`` with *cfg*."""
    call = f"from setuptools import setup\nsetup(name='p', version='1', {py})\n"
    return in_directory(
        {"setup.py": call, "setup.cfg": f"[metadata]\n{cfg}\n", **files}
    )


def by_caller(entry: str | None) -> Build:
    """A project of an Apache-2.0 licence read from its directory, and a
    caller who concludes MIT with the provenance *entry*."""

    def build(tmp: Path) -> Graph:
        root = write_project(tmp / "d", Sources('license = "Apache-2.0"\n'))
        held = read_project(root)[0]
        entries = {} if entry is None else {"license_concluded": entry}
        return project_graph(
            replace(
                held,
                license_concluded="MIT",
                provenance={**held.provenance, **entries},
            )
        )

    return build


def caller_gives_both(_tmp: Path) -> Graph:
    """A caller who gives both licences."""
    model = ProjectMetadata(name="demo", version="1", license_name="Apache-2.0")
    model.license_concluded = "MIT"
    return project_graph(model)


def installed(route: str, headers: str, **files: bytes) -> Build:
    """The dependency ``loomdep`` with *headers* and the licence *files*."""

    def build(tmp: Path) -> Graph:
        named = {f"licenses/{name}": data for name, data in files.items()}
        with pytest.MonkeyPatch.context() as patch:
            patch.syspath_prepend(str(dep.install(tmp / "site", headers, named)))
            return dep.ROUTES[route](tmp)

    return build


def expression(value: str) -> str:
    return f'license = "{value}"\n'


def licence_text(value: str) -> str:
    return f"license = {{text = {json.dumps(value)}}}\n"


def built(case: Case, tmp: Path) -> tuple[Graph, str]:
    graph = case.build(tmp)
    if case.package is None:
        return graph, main_package(graph)
    return graph, dep.package_id(graph, case.package)


def lacking(case: Case, tmp: Path) -> list[str]:
    """What the SBOM of *case* lacks of the record wanted, and of what is
    declared and concluded, one line each."""
    graph, package = built(case, tmp)
    found = said(graph, package)
    lacks = missing(graph, package, case.wanted)
    if (found.declared, found.concluded) != (case.declared, case.concluded):
        lacks.append(f"declared {found.declared}, concluded {found.concluded}")
    return lacks
