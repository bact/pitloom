# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The outermost model directory owns its files, on every route: an
``.mlpackage`` holding an ``.mlmodelc`` and a SavedModel is one model on
``loom model DIR``, ``loom model`` on its folder, the library, a project,
the Hatchling hook and a wheel, with the same files, and each inner
directory is said once (``serialization-ambiguous/nested``), never a model.

See also: test_model_directory_surfaces.py (one directory on every
surface) and test_model_directory_links.py (a link out of a model folder).
"""

from __future__ import annotations

import json
import logging
import re
import shutil
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import (
    generate,
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract._model_directory import inner_directories
from pitloom.extract._model_directory_disk import local_directory_candidate
from pitloom.logging_config import CODE_ATTR
from tests._loom_child import run_loom
from tests._model_fixtures import (
    copy_directory_fixture,
    marked,
    write_model_project,
)
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.extract.conftest import make_hook, staged_sbom
from tests.extract.model_grouping._grouping_fixtures import put_read

pytestmark = pytest.mark.platform

_F = AiModelFormat
_NESTED = "serialization-ambiguous/nested"
#: The file a line names.
_FILE = re.compile(r"FILE=(.+?): ")
_SURFACES = [
    "cli-dir",
    "cli-folder",
    "library-model",
    "library",
    "project",
    "hook",
    "wheel",
]


def _outer(folder: Path) -> Path:
    """An ``.mlpackage`` in *folder* holding an ``.mlmodelc`` (a bundle)
    and a SavedModel (a container), each alone a model."""
    outer = copy_directory_fixture(_F.COREML_PACKAGE, folder)
    copy_directory_fixture(_F.COREML_COMPILED, outer)
    copy_directory_fixture(_F.TF_SAVEDMODEL, outer)
    return outer


def _demoting(folder: Path) -> Path:
    """An ``.mlpackage`` in *folder* holding a SavedModel with an ``.onnx``
    directly in it: alone, that SavedModel would be no model directory
    (the ``.onnx`` demotes it)."""
    outer = copy_directory_fixture(_F.COREML_PACKAGE, folder)
    saved = copy_directory_fixture(_F.TF_SAVEDMODEL, outer)
    put_read(_F.ONNX, saved, "model.onnx")
    return outer


def _project_sbom(project: Path, out: Path, hook: bool) -> None:
    if not hook:
        generate_project_sbom(project, output_path=out, offline=True)
        return
    build_data: dict[str, Any] = {}
    builder = make_hook(str(project), {})
    builder.initialize("standard", build_data)
    staged = staged_sbom(build_data)
    assert staged is not None
    shutil.copyfile(staged, out)
    builder.finalize("standard", build_data, "")


def _write(
    surface: str, tmp_path: Path, build: Callable[[Path], Path] = _outer
) -> tuple[Path, int | None]:
    """The SBOM *surface* writes of the nested directories *build* makes,
    and the ``nested`` lines a child ``loom`` said (``None``: said in
    process)."""
    out = tmp_path / "out.spdx3.json"
    if surface.startswith(("cli", "library")):
        outer = build(tmp_path / "models")
        target = outer.parent if surface == "cli-folder" else outer
        if surface == "library-model":
            generate_model_sbom(target, output_path=out)
        elif surface == "library":
            generate(target, output_path=out)
        else:
            done = run_loom(["model", str(target), "-o", str(out)], tmp_path)
            assert done.returncode == 0, done.stderr
            return out, done.stderr.count(f"[{_NESTED}]".encode())
    elif surface == "wheel":
        outer = build(tmp_path / "src")
        members = {
            f"demo/{p.relative_to(outer.parent).as_posix()}": p.read_bytes()
            for p in sorted(outer.rglob("*"))
            if p.is_file()
        }
        members["demo/__init__.py"] = b""
        wheel = write_model_wheel(tmp_path / "dist", members)
        generate_wheel_sbom(wheel, output_path=out)
    else:
        project = write_model_project(tmp_path / "proj", [])
        build(project / "demo")
        _project_sbom(project, out, hook=surface == "hook")
    return out, None


@pytest.mark.parametrize("surface", _SURFACES)
def test_the_outermost_model_directory_owns_its_files_on_every_route(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="pitloom"):
        out, said = _write(surface, tmp_path)
    if said is None:
        said = sum(getattr(r, CODE_ATTR, None) == _NESTED for r in caplog.records)
    # The .mlmodelc and the SavedModel, once each, on every route: each lists
    # the outer directory's files once, through one helper
    # (say_inner_directories). A wheel and a project recognise the inner
    # directories by the recognition their member list already made
    # (recognised_inside), loom model and the library by each marker read
    # on disk; both find the same two.
    assert said == 2
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    [package] = [e for e in graph if e.get("type") == "ai_AIPackage"]
    assert package["name"] == "tiny"
    by_id = {e.get("spdxId"): e for e in graph}
    contained = sorted(
        by_id[i]["name"].split("tiny.mlpackage/", 1)[1]
        for e in graph
        if e.get("type") == "Relationship" and e.get("from") == package["spdxId"]
        for i in e["to"]
        if by_id.get(i, {}).get("type") == "software_File"
    )
    reference = _outer(tmp_path / "reference")
    assert contained == sorted(
        p.relative_to(reference).as_posix() for p in reference.rglob("*") if p.is_file()
    )
    assert not any("Another serialisation" in str(e.get("comment")) for e in graph)
    assert_spdx3_valid(out)


def test_only_a_recognised_inner_directory_is_said(tmp_path: Path) -> None:
    """A directory named as a bundle with no marker is no model directory:
    not said; a producer that looks for none says none."""
    outer = _outer(tmp_path)
    (outer / "fake.mlmodelc").mkdir()
    (outer / "fake.mlmodelc" / "x.bin").write_bytes(b"")
    candidate = local_directory_candidate(outer, outer.name, marked(_F.COREML_PACKAGE))
    files = candidate.files()
    assert inner_directories(candidate, files) == [
        ("tiny.mlmodelc", _F.COREML_COMPILED),
        ("tiny_savedmodel", _F.TF_SAVEDMODEL),
    ]
    assert not inner_directories(replace(candidate, inner_format=None), files)


@pytest.mark.parametrize("surface", ["project", "hook", "wheel", "library"])
def test_a_demoting_container_inside_a_model_directory_is_only_nested(
    tmp_path: Path, surface: str, caplog: pytest.LogCaptureFixture
) -> None:
    """The SavedModel is under the ``.mlpackage``: its ``.onnx`` is not asked
    whether it demotes it, so no ``marker`` line names it, only the one
    ``nested`` line."""
    with caplog.at_level(logging.INFO, logger="pitloom"):
        _write(surface, tmp_path, _demoting)
    said = sorted(
        (getattr(r, CODE_ATTR), re.split(r"[\\/]", named)[-1])
        for r in caplog.records
        if r.levelno == logging.INFO and r.name.startswith("pitloom.extract")
        for named in _FILE.findall(r.getMessage())
    )
    # The .mlpackage is read, but for one in a wheel.
    unread = [("no-reader", "tiny.mlpackage")] if surface == "wheel" else []
    assert said == [*unread, (_NESTED, "tiny_savedmodel")]
