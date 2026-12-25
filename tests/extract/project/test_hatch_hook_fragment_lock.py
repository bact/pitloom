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
from pitloom.extract.lock.cascade import has_lock_file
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


_SETTING = "set use-lockfile = false in [tool.pitloom] (a wheel's SBOM reads no lock"
_PLAIN = "take the fragment out, regenerate the base SBOM"


@pytest.mark.parametrize(
    ("lock", "settings", "said"),
    [
        (True, "", _SETTING),
        (False, "", _PLAIN),
        (True, "use-lockfile = false", _PLAIN),
    ],
    ids=["lock", "no-lock", "lock-not-used"],
)
@pytest.mark.parametrize("embed", [False, True], ids=["hook", "embed-wheel"])
def test_a_dangling_reference_in_a_wheel_names_the_setting(
    tmp_path: Path, lock: bool, settings: str, said: str, embed: bool
) -> None:
    project = _project(tmp_path, lock=lock, settings=settings)
    _fragment(project, _base(project))
    if said == _PLAIN:  # Its ids are those of the build, until a file changes.
        (project / "demo" / "__init__.py").write_bytes(b"x = 2\n")
    wheel = make_wheel(tmp_path, extra={"demo/__init__.py": b"x = 2\n"})
    with pytest.raises(FragmentMergeError) as raised:
        if embed:
            embed_wheel_sbom(wheel, project_dir=project)
        else:
            _build(project)
    assert said in str(raised.value)


@pytest.mark.parametrize("about", ["demo", "attrs"])
def test_with_the_setting_the_build_and_the_project_merge(
    tmp_path: Path, about: str
) -> None:
    project = _project(tmp_path, settings="use-lockfile = false")
    _fragment(project, _base(project), about)
    _build(project)
    merged = json.loads(generate_project_sbom(project))["@graph"]
    assert [e for e in merged if e.get("statement") == "reviewed"]


@pytest.mark.parametrize(
    "name",
    [
        *("pylock.toml", "uv.lock", "poetry.lock", "pdm.lock", "Pipfile.lock"),
        "requirements.txt",
    ],
)
def test_has_lock_file_of_each_source(tmp_path: Path, name: str) -> None:
    assert not has_lock_file(tmp_path)
    (tmp_path / name).mkdir()
    assert not has_lock_file(tmp_path)
    (tmp_path / name).rmdir()
    (tmp_path / name).write_bytes(b"")
    assert has_lock_file(tmp_path)
