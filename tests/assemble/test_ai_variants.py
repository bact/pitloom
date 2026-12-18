# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Read serialisations of one model in the SBOM: every route that scans
models (``loom generate``, the library's project route, the Hatchling hook,
a wheel) keeps each read file's ``ai_AIPackage`` and adds one ``hasVariant``
from the primary's package to each variant's, with no comment; the claim
that they are one model is on the variant's package. Nothing else changes;
the SBOM is schema-valid and the same bytes run to run. ``loom model``
keeps its behaviour: a folder of several read files is refused, a file
named on its own is one model.

See also: tests/extract/model_grouping/test_model_variants.py (the rule)
and tests/extract/model_grouping/test_model_variants_scan.py (the record).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import re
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
_ROUTES = ["cli", "library", "hook", "wheel"]
#: Each read file beside ``model.safetensors`` and the config, by default.
_READS = ((_F.ONNX, "model.onnx"), (_F.PYTORCH, "model.pt"))
#: What every route draws of :data:`_READS`: (from, to), each package by the
#: name of its model file.
_DRAWN = [
    ("demo/model.safetensors", "demo/model.onnx"),
    ("demo/model.safetensors", "demo/model.pt"),
]
#: The claim on a variant's package; the source is its file, in a wheel by
#: its path there, with the wheel as its container.
_CLAIM = (
    r"variant_of: Source: (demo/)?{} \| Kind: artifact-name( \| Container: \S+)?"
    r" \| Asserter: sbom-tool \| Method: synthesized"
    r" \| Technique: same-folder-grouping \| Basis: inferred"
)

_Reads = tuple[tuple[AiModelFormat, str], ...]


def _model_folder(folder: Path, reads: _Reads) -> Path:
    """``model.safetensors`` and each of *reads* beside one Hugging Face
    model ``config.json`` in *folder*."""
    hf_folder(folder)
    for fmt, name in reads:
        put_read(fmt, folder, name)
    return folder


def _project(tmp_path: Path, reads: _Reads) -> Path:
    project = write_model_project(tmp_path / "proj", [])
    _model_folder(project / "demo", reads)
    return project


def _write(route: str, tmp_path: Path, reads: _Reads = _READS) -> Path:
    """The SBOM *route* writes of the project (or its wheel) holding
    :func:`_model_folder`."""
    out = tmp_path / f"{route}.spdx3.json"
    if route == "wheel":
        staged = _model_folder(tmp_path / "staged", reads)
        members = {f"demo/{p.name}": p.read_bytes() for p in sorted(staged.iterdir())}
        wheel = write_model_wheel(tmp_path / "dist", members)
        generate_wheel_sbom(wheel, output_path=out)
        return out
    project = _project(tmp_path, reads)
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
    return str(element.get("relationshipType", "")).endswith("hasVariant")


def _model_files(graph: list[dict[str, Any]]) -> dict[str, str]:
    """Each AI package's id to the name of its model file (the file it
    ``contains`` whose name ends in its own format's suffix)."""
    by_id = {e.get("spdxId"): e for e in graph}
    found: dict[str, str] = {}
    for e in graph:
        if not str(e.get("relationshipType", "")).endswith("contains"):
            continue
        if by_id[e["from"]].get("type") != "ai_AIPackage":
            continue
        for to in e["to"]:
            name = by_id[to].get("name", "")
            if not name.endswith(("config.json", ".msgpack")):
                found.setdefault(e["from"], name)
    return found


def _drawn(graph: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Each ``hasVariant`` as (from, to), each package by its model file."""
    files = _model_files(graph)
    return sorted(
        (files[e["from"]], files[to]) for e in graph if _is_variant(e) for to in e["to"]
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
    assert all(len(e["to"]) == 1 and "comment" not in e for e in variants)
    assert all("#Relationship-variant-" in e["spdxId"] for e in variants)
    files = _model_files(graph)
    for package in packages:
        name = files[package["spdxId"]].rsplit("/", 1)[-1]
        claimed = re.search(_CLAIM.format(re.escape(name)), package["comment"])
        assert (claimed is not None) is (
            name != "model.safetensors"
        )  # never on the primary
    assert_no_path(tmp_path, out.read_text(encoding="utf-8"))
    assert_spdx3_valid(out)


def test_a_project_and_its_wheel_draw_the_same(tmp_path: Path) -> None:
    project = _drawn(_graph(_write("library", tmp_path / "p")))
    wheel = _drawn(_graph(_write("wheel", tmp_path / "w")))
    assert project == wheel == _DRAWN


@pytest.mark.parametrize(
    ("reads", "packages", "drawn"),
    [
        pytest.param((), 1, [], id="one-file"),
        pytest.param(_READS[:1], 2, _DRAWN[:1], id="one-variant"),
        pytest.param((*_READS, (_F.ONNX, "m1.onnx")), 4, _DRAWN[1:], id="same-format"),
        pytest.param(
            ((_F.ONNX, "other.onnx"), (_F.PYTORCH, "unrelated.pt")),
            3,
            [],
            id="unrelated-models",
        ),
    ],
)
def test_what_is_and_is_not_a_variant(
    tmp_path: Path, reads: _Reads, packages: int, drawn: list[tuple[str, str]]
) -> None:
    graph = _graph(_write("library", tmp_path, reads))
    assert len([e for e in graph if e.get("type") == "ai_AIPackage"]) == packages
    assert _drawn(graph) == drawn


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
    project = _project(tmp_path, _READS)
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
    folder = _model_folder(tmp_path / "hf", _READS)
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
    assert not [e for e in graph if _is_variant(e)]
    assert b"variant_of" not in out.read_bytes()
