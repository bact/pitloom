# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fragment written against a ``loom project`` SBOM of a project with a lock
file, merged into a wheel's SBOM, which reads no lock: the error names the
setting that gives both the same ids, and it does.

See also: tests/extract/project/test_hatch_hook_locked_deps.py.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import FragmentMergeError, generate_project_sbom
from pitloom.embed import embed_wheel_sbom
from tests._wheel_fixtures import make_wheel

from ..conftest import make_hook

pytestmark = pytest.mark.platform

_LOCK = (
    'version = 1\nrequires-python = ">=3.10"\n'
    '[[package]]\nname = "demo"\nversion = "1.0"\nsource = { editable = "." }\n'
    'dependencies = [{ name = "attrs" }]\n'
    '[[package]]\nname = "attrs"\nversion = "23.1.0"\n'
    'source = { registry = "https://pypi.org/simple" }\n'
)


def _project(root: Path, *, settings: str = "") -> Path:
    project = root / "p"
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_bytes(b"x = 1\n")
    _configure(project, settings)
    (project / "uv.lock").write_bytes(_LOCK.encode())
    return project


def _configure(project: Path, settings: str) -> None:
    text = (
        '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        '[project]\nname = "demo"\nversion = "1.0"\ndependencies = ["attrs"]\n'
        f"[tool.pitloom]\noffline = true\n{settings}\n"
        '[tool.pitloom.fragment]\nfiles = ["frag.json"]\n'
    )
    (project / "pyproject.toml").write_bytes(text.encode())


def _fragment(project: Path, base: dict[str, Any], about: str = "demo") -> None:
    """An annotation of *base*'s package *about*, as ``frag.json``."""
    (package,) = [
        element
        for element in base["@graph"]
        if element["type"] == "software_Package" and element.get("name") == about
    ]
    created = next(e for e in base["@graph"] if e["type"] == "CreationInfo")
    agents = [e for e in base["@graph"] if e.get("spdxId") in created["createdBy"]]
    created.pop("createdUsing", None)
    note = {
        "type": "Annotation",
        "spdxId": "https://example.org/n#a",
        "creationInfo": created["@id"],
        "annotationType": "other",
        "statement": "reviewed",
        "subject": package["spdxId"],
    }
    graph = [created, *agents, note]
    (project / "frag.json").write_text(
        json.dumps({"@context": base["@context"], "@graph": graph}), encoding="utf-8"
    )


def _base(project: Path, **options: Any) -> dict[str, Any]:
    """The base SBOM, made with no fragment there."""
    base: dict[str, Any] = json.loads(generate_project_sbom(project, **options))
    return base


def _build(project: Path) -> None:
    hook = make_hook(str(project), {})
    data: dict[str, Any] = {}
    hook.initialize("standard", data)
    hook.finalize("standard", data, "")


def _wheel(folder: Path) -> Path:
    """The project's wheel: its ids are the project's, but for the lock."""
    metadata = (
        b"Metadata-Version: 2.4\nName: demo\nVersion: 1.0\nRequires-Dist: attrs\n"
    )
    files = {"demo/__init__.py": b"x = 1\n", "demo-1.0.dist-info/METADATA": metadata}
    return make_wheel(folder, extra=files)


@pytest.mark.parametrize("lock", [True, False], ids=["lock", "lock-left-out"])
@pytest.mark.parametrize("embed", [False, True], ids=["hook", "embed-wheel"])
def test_a_dangling_reference_in_a_wheel_names_the_setting(
    tmp_path: Path, lock: bool, embed: bool
) -> None:
    """Also where the lock is not there to see: an sdist that leaves it out."""
    project = _project(tmp_path)
    _fragment(project, _base(project))
    if not lock:
        (project / "uv.lock").unlink()
    wheel = _wheel(tmp_path)
    with pytest.raises(FragmentMergeError) as raised:
        if embed:
            embed_wheel_sbom(wheel, project_dir=project)
        else:
            _build(project)
    text = str(raised.value)
    assert "of a project with a lock or pin file" in text
    assert "set use-lockfile = false in [tool.pitloom] first" in text


@pytest.mark.parametrize("about", ["demo", "attrs"])
def test_with_the_setting_the_build_and_the_project_merge(
    tmp_path: Path, about: str
) -> None:
    project = _project(tmp_path, settings="use-lockfile = false")
    _fragment(project, _base(project), about)
    _build(project)
    embed_wheel_sbom(_wheel(tmp_path), project_dir=project)
    merged = json.loads(generate_project_sbom(project))["@graph"]
    assert [e for e in merged if e.get("statement") == "reviewed"]
