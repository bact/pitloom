# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A fragment written against a ``loom project`` SBOM of a project with a lock
file, merged by the build hook, which reads no lock: the error names the lock
file and the two ways that work, and both work.

See also: tests/extract/project/test_hatch_hook_locked_deps.py.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import FragmentMergeError, generate_project_sbom
from pitloom.extract.lock.cascade import present_lock_file
from pitloom.id_registry import IdRegistry
from tests._wheel_fixtures import run_cli

from ..conftest import make_hook

pytestmark = pytest.mark.platform

_LOCK = (
    'version = 1\nrequires-python = ">=3.10"\n'
    '[[package]]\nname = "demo"\nversion = "1.0"\nsource = { editable = "." }\n'
    'dependencies = [{ name = "attrs" }]\n'
    '[[package]]\nname = "attrs"\nversion = "23.1.0"\n'
    'source = { registry = "https://pypi.org/simple" }\n'
)


def _project(root: Path, *, lock: bool = True, settings: str = "") -> Path:
    project = root / "p"
    (project / "demo").mkdir(parents=True)
    (project / "demo" / "__init__.py").write_bytes(b"x = 1\n")
    _configure(project, settings)
    if lock:
        (project / "uv.lock").write_bytes(_LOCK.encode())
    return project


def _configure(project: Path, settings: str) -> None:
    text = (
        '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        '[project]\nname = "demo"\nversion = "1.0"\ndependencies = ["attrs"]\n'
        f"[tool.pitloom]\n{settings}\n"
        '[tool.pitloom.fragment]\nfiles = ["frag.json"]\n'
    )
    (project / "pyproject.toml").write_bytes(text.encode())


def _fragment(project: Path, base: dict[str, Any]) -> None:
    """An annotation of *base*'s main package, as ``frag.json``."""
    (package,) = [
        element
        for element in base["@graph"]
        if element["type"] == "software_Package" and element.get("name") == "demo"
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


@pytest.mark.parametrize(
    ("lock", "settings", "named"),
    [(True, "", True), (False, "", False), (True, "use-lockfile = false", False)],
    ids=["lock", "no-lock", "lock-not-used"],
)
def test_a_dangling_reference_in_a_build_names_the_lock_file(
    tmp_path: Path, lock: bool, settings: str, named: bool
) -> None:
    project = _project(tmp_path, lock=lock, settings=settings)
    base = _base(project)
    _fragment(project, base)
    if not named:  # Its ids are those of the build, until a file changes.
        (project / "demo" / "__init__.py").write_bytes(b"x = 2\n")
    with pytest.raises(FragmentMergeError) as raised:
        _build(project)
    said = str(raised.value)
    assert ("does not read uv.lock" in said) is named
    assert ("--no-use-lockfile" in said) is named
    assert ("take the fragment out" in said) is not named


def test_a_base_made_without_the_lock_merges_in_the_build(tmp_path: Path) -> None:
    project = _project(tmp_path)
    _fragment(project, _base(project, use_lockfile=False))
    _build(project)


def test_a_base_whose_ids_are_pinned_merges_in_the_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    project = _project(tmp_path)
    base = _base(project)
    saved = tmp_path / "base.json"
    saved.write_text(json.dumps(base), encoding="utf-8")
    registry = project / "ids.json"
    done = run_cli(
        *(monkeypatch, capsys, "id", "import", saved),
        *("--project-dir", project, "-o", registry),
    )
    assert done.status == 0, done.err
    assert isinstance(IdRegistry.load(registry), IdRegistry)
    _configure(project, 'id-registry = "ids.json"')
    _fragment(project, base)
    _build(project)


def test_present_lock_file_is_the_first_of_the_cascade(tmp_path: Path) -> None:
    assert present_lock_file(tmp_path) is None
    (tmp_path / "requirements.txt").write_bytes(b"attrs\n")
    (tmp_path / "pylock.toml").mkdir()
    assert present_lock_file(tmp_path) is None
    for name in ("Pipfile.lock", "pdm.lock", "poetry.lock", "uv.lock"):
        (tmp_path / name).write_bytes(b"")
        assert present_lock_file(tmp_path) == name
