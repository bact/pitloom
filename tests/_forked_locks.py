# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Projects whose lock holds ``loom-a`` at several versions, of each format, and
what their SBOM has of it.

See also: tests/assemble/test_dep_locked_several.py,
tests/assemble/test_dep_locked_others.py.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom import generate_project_sbom

ENTRY = '[[{table}]]\nname = "{name}"\nversion = "{version}"\n{more}\n'
UV_SOURCE = 'source = { registry = "https://pypi.org/simple" }\n'
_UV_DEP = (
    '{{ name = "loom-a", version = "{0}", source = {{ registry = '
    '"https://pypi.org/simple" }}, marker = "python_full_version {1} \'3.8\'" }}'
)


def pylock(*versions: str) -> tuple[str, str]:
    return "pylock.toml", 'lock-version = "1.0"\ncreated-by = "t"\n' + "".join(
        ENTRY.format(table="packages", name="loom-a", version=one, more="")
        for one in versions
    )


def poetry(*versions: str) -> tuple[str, str]:
    more = 'optional = false\npython-versions = "*"\ngroups = ["main"]\nfiles = []\n'
    return "poetry.lock", "".join(
        ENTRY.format(table="package", name="loom-a", version=one, more=more)
        for one in versions
    ) + (
        '[metadata]\nlock-version = "2.1"\npython-versions = "*"\ncontent-hash = "0"\n'
    )


def uv(*versions: str) -> tuple[str, str]:
    """The first for Python before 3.8, so not here; the last for the others."""
    deps = [
        _UV_DEP.format(one, "<" if place == 0 else ">=")
        for place, one in enumerate(versions)
    ]
    return (
        "uv.lock",
        'version = 1\nrequires-python = ">=3.7"\n'
        + "".join(
            ENTRY.format(table="package", name="loom-a", version=one, more=UV_SOURCE)
            for one in versions
        )
        + '[[package]]\nname = "demo"\nversion = "1"\nsource = { editable = "." }\n'
        + f"dependencies = [{', '.join(deps)}]\n",
    )


def pdm(*versions: str) -> tuple[str, str]:
    more = 'groups = ["default"]\n'
    return "pdm.lock", '[metadata]\ngroups = ["default"]\nlock_version = "4.5.0"\n' + (
        "".join(
            ENTRY.format(table="package", name="loom-a", version=one, more=more)
            for one in versions
        )
    )


LOCKS = {"pdm": pdm, "pylock": pylock, "poetry": poetry, "uv": uv}


def install(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    installed: str,
    folder: str = "loom_a",
) -> None:
    info = tmp_path / "site" / f"{folder}-{installed}.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_bytes(
        f"Metadata-Version: 2.1\nName: loom-a\nVersion: {installed}\nAuthor: Ann\n"
        "License-Expression: MIT\nHome-page: https://example.com/x\n"
        "Summary: One\n".encode()
    )
    monkeypatch.syspath_prepend(str(tmp_path / "site"))


def locked_graph(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    lock: tuple[str, str],
    installed: str | None,
    needs: tuple[str, ...] = ("loom-a",),
    *,
    folder: str = "loom_a",
) -> list[dict[str, Any]]:
    if installed is not None:
        install(tmp_path, monkeypatch, installed, folder)
    project = tmp_path / "p"
    project.mkdir()
    (project / "demo.py").write_text("", encoding="utf-8")
    (project / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["hatchling"]\n'
        'build-backend = "hatchling.build"\n[project]\nname = "demo"\n'
        f'version = "1"\ndependencies = {json.dumps(needs)}\n',
        encoding="utf-8",
    )
    (project / lock[0]).write_text(lock[1], encoding="utf-8")
    graph: list[dict[str, Any]] = json.loads(
        generate_project_sbom(project, offline=True)
    )["@graph"]
    return graph


def packages(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        one
        for one in graph
        if one["type"] == "software_Package" and one["name"] == "loom-a"
    ]


def conflicts(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The conflict records of the version of the dependency."""
    subjects = {one["spdxId"] for one in packages(graph)}
    found = [
        json.loads(one["statement"])
        for one in graph
        if one["type"] == "Annotation" and one["subject"] in subjects
    ]
    return [one for one in found if one["kind"] == "conflict"]


def main_records(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The conflict records of the lock's pins, on the main package."""
    found = [
        json.loads(one["statement"]) for one in graph if one["type"] == "Annotation"
    ]
    return [
        one
        for one in found
        if one["kind"] == "conflict" and one["field"] == "locked_dependency"
    ]
