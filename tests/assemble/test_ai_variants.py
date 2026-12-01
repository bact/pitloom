# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read serialisations of one model in the SBOM: every route that scans
models (``loom generate``, the library's project route, the Hatchling hook,
a wheel) keeps each read file's ``ai_AIPackage`` and adds one ``hasVariant``
from the primary's package to each variant's, its comment naming the basis.
Nothing else changes; the SBOM is schema-valid and the same bytes run to
run. ``loom model`` keeps its behaviour: a folder of several read files is
refused, a file named on its own is one model.

See also: tests/extract/model_grouping/test_model_variants.py (the rule)
and tests/extract/model_grouping/test_model_variants_scan.py (the record).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom, generate_wheel_sbom
from pitloom.assemble.spdx3 import ai as spdx3_ai
from pitloom.core.ai_metadata import AiModelFormat
from tests._loom_child import run_loom
from tests._model_fixtures import write_model_project
from tests._path_leak import assert_no_path
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.extract.conftest import make_hook, staged_sbom
from tests.extract.model_grouping._grouping_fixtures import hf_folder, put_read

pytestmark = pytest.mark.platform

_F = AiModelFormat
_HAS_VARIANT = "hasVariant"
_ROUTES = ["cli", "library", "hook", "wheel"]
_BASIS = (
    "basis: same directory, whose config.json is a Hugging Face model config, "
    "each format met once there, and file names alike (one stem, or both "
    "Hugging Face conventional weight file names)"
)
#: What every route draws: (from, to, comment), each package by its file.
_DRAWN = [
    (
        "demo/model.safetensors",
        "demo/model.onnx",
        "Inferred, not measured: the onnx file is another serialisation of the "
        f"model of the safetensors file; {_BASIS}",
    ),
    (
        "demo/model.safetensors",
        "demo/model.pt",
        "Inferred, not measured: the pytorch file is another serialisation of "
        f"the model of the safetensors file; {_BASIS}",
    ),
]


def _model_folder(folder: Path, *, onnx: int = 1) -> Path:
    """``model.safetensors``, ``model.pt`` and *onnx* ONNX files beside one
    Hugging Face model ``config.json`` in *folder*."""
    hf_folder(folder)
    put_read(_F.PYTORCH, folder, "model.pt")
    for index in range(onnx):
        put_read(_F.ONNX, folder, "model.onnx" if index == 0 else f"m{index}.onnx")
    return folder


def _project(tmp_path: Path, *, onnx: int = 1) -> Path:
    project = write_model_project(tmp_path / "proj", [])
    _model_folder(project / "demo", onnx=onnx)
    return project


def _write(route: str, tmp_path: Path, *, onnx: int = 1) -> Path:
    """The SBOM *route* writes of the project (or its wheel) holding
    :func:`_model_folder`."""
    out = tmp_path / f"{route}.spdx3.json"
    if route == "wheel":
        staged = _model_folder(tmp_path / "staged", onnx=onnx)
        members = {f"demo/{p.name}": p.read_bytes() for p in sorted(staged.iterdir())}
        wheel = write_model_wheel(tmp_path / "dist", members)
        generate_wheel_sbom(wheel, output_path=out)
        return out
    project = _project(tmp_path, onnx=onnx)
    if route == "cli":
        done = run_loom(
            ["generate", str(project), "--offline", "-o", str(out)], tmp_path
        )
        assert done.returncode == 0, done.stderr
    elif route == "library":
        generate_project_sbom(project, output_path=out, offline=True)
    else:
        build_data: dict[str, Any] = {}
        hook = make_hook(str(project), {})
        hook.initialize("standard", build_data)
        staged_file = staged_sbom(build_data)
        assert staged_file is not None
        shutil.copyfile(staged_file, out)
        hook.finalize("standard", build_data, "")
    return out


def _graph(path: Path) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8"))["@graph"]
    return graph


def _is_variant(element: dict[str, Any]) -> bool:
    return str(element.get("relationshipType", "")).endswith(_HAS_VARIANT)


def _drawn(graph: list[dict[str, Any]]) -> list[tuple[str, str, str]]:
    """Each ``hasVariant`` as (from, to, comment), each package by the name
    of its model file (the one it ``contains`` with no comment), sorted."""
    by_id = {e.get("spdxId"): e for e in graph}
    files = {
        e["from"]: by_id[e["to"][0]]["name"]
        for e in graph
        if str(e.get("relationshipType", "")).endswith("contains")
        and "comment" not in e
        and by_id[e["to"][0]].get("type") == "software_File"
    }
    return sorted(
        (files[e["from"]], files[to], e["comment"])
        for e in graph
        if _is_variant(e)
        for to in e["to"]
    )


@pytest.mark.parametrize("route", _ROUTES)
def test_every_route_draws_one_has_variant_per_variant(
    tmp_path: Path, route: str
) -> None:
    out = _write(route, tmp_path)
    graph = _graph(out)
    assert _drawn(graph) == _DRAWN
    packages = [e for e in graph if e.get("type") == "ai_AIPackage"]
    assert len(packages) == 3  # each read file its own, as before
    variants = [e for e in graph if _is_variant(e)]
    assert all(len(e["to"]) == 1 for e in variants)
    assert all("#Relationship-variant-" in e["spdxId"] for e in variants)
    assert_no_path(tmp_path, out.read_text(encoding="utf-8"))
    assert_spdx3_valid(out)


def test_a_project_and_its_wheel_draw_the_same(tmp_path: Path) -> None:
    project = _drawn(_graph(_write("library", tmp_path / "p")))
    wheel = _drawn(_graph(_write("wheel", tmp_path / "w")))
    assert project == wheel == _DRAWN


def test_a_same_format_pair_is_no_variant(tmp_path: Path) -> None:
    graph = _graph(_write("library", tmp_path, onnx=2))
    assert len([e for e in graph if e.get("type") == "ai_AIPackage"]) == 4
    assert _drawn(graph) == [_DRAWN[1]]  # the .pt only: its format is met once


def _is_one_of(value: object, ids: set[str]) -> bool:
    return isinstance(value, str) and value in ids


def _without_variants(graph: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """*graph* less its ``hasVariant`` relationships and their ids."""
    gone = {e["spdxId"] for e in graph if _is_variant(e)}
    kept = []
    for element in graph:
        if element.get("spdxId") in gone:
            continue
        kept.append(
            {
                k: [x for x in v if not _is_one_of(x, gone)]
                if isinstance(v, list)
                else v
                for k, v in element.items()
            }
        )
    return kept


def test_only_relationships_are_added_and_the_bytes_are_stable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    project = _project(tmp_path)
    first, second, before = (tmp_path / f"{n}.json" for n in ("a", "b", "before"))
    generate_project_sbom(project, output_path=first, offline=True)
    generate_project_sbom(project, output_path=second, offline=True)
    assert first.read_bytes() == second.read_bytes()
    assert b"2023-11-14T22:13:20Z" in first.read_bytes()
    with monkeypatch.context() as patched:
        patched.setattr(spdx3_ai, "add_variant_relationships", lambda *_: None)
        generate_project_sbom(project, output_path=before, offline=True)
    after = _graph(first)
    assert _drawn(after) == _DRAWN  # the input really differs
    assert not _drawn(_graph(before))
    assert _without_variants(after) == _graph(before)


def test_loom_model_keeps_its_behaviour(tmp_path: Path) -> None:
    folder = _model_folder(tmp_path / "hf")
    refused = run_loom(["model", str(folder), "-o", str(tmp_path / "f.json")], tmp_path)
    assert refused.returncode != 0
    assert b"[model-ambiguous]" in refused.stderr
    out = tmp_path / "m.json"
    named = run_loom(
        ["model", str(folder / "model.safetensors"), "-o", str(out)], tmp_path
    )
    assert named.returncode == 0, named.stderr
    graph = _graph(out)
    assert [e["name"] for e in graph if e.get("type") == "ai_AIPackage"] == ["model"]
    assert not _drawn(graph)
