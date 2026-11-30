# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every surface lists one model in several serialisations alike: ``loom
model`` on the file and on its folder, the library's model and project
routes, the Hatchling hook and a wheel give one ``ai_AIPackage`` that
``contains`` each unread serialisation, the file's comment naming its
format. The SBOM is schema-valid, and the same bytes whatever the order the
files are found in.

See also: test_model_grouping_scan.py (the entries) and
tests/extract/test_sidecar_only_surfaces.py (a file with no read sibling).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path, PurePosixPath
from typing import Any

import pytest

from pitloom.assemble import (
    enrich_model,
    generate_model_sbom,
    generate_project_sbom,
    generate_wheel_sbom,
)
from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract import _model_folder, _model_named, scanner_project
from pitloom.extract.scan_candidates import ModelCandidate
from tests._loom_child import run_loom
from tests._model_fixtures import write_model_project
from tests._path_leak import assert_no_path
from tests._spdx3_validate import assert_spdx3_valid
from tests._wheel_models import write_model_wheel
from tests.extract.conftest import make_hook, staged_sbom
from tests.extract.model_grouping._grouping_fixtures import (
    CODE,
    codes,
    hf_folder,
    put_unread,
)

pytestmark = pytest.mark.platform

_F = AiModelFormat
#: Unread formats (TensorFlow Lite, read since choice U4, was the third).
_UNREAD = (_F.FLAX, _F.OPENVINO, _F.RUST_OT)
_SURFACES = ["cli-file", "cli-folder", "library-model", "project", "hook", "wheel"]
#: What every surface lists: each file's name and its element's comment.
_LISTED = [
    (
        "flax_model.msgpack",
        "Another serialisation of the model, format flax, not read; recognised "
        "by file name and first byte (declared by its name)",
    ),
    (
        "openvino_model.bin",
        "Weights file of openvino_model.xml, another serialisation of the model, "
        "format openvino, not read; recognised by XML root net with a version "
        "number, then layers, and a same-stem .bin (measured)",
    ),
    (
        "openvino_model.xml",
        "Another serialisation of the model, format openvino, not read; "
        "recognised by XML root net with a version number, then layers, and a "
        "same-stem .bin (measured)",
    ),
    (
        "rust_model.ot",
        "Another serialisation of the model, format rust_ot, not read; "
        "recognised by file name and ZIP signature (declared by its name)",
    ),
]


def _write(surface: str, tmp_path: Path) -> Path:
    """The SBOM *surface* writes of a folder holding ``model.safetensors``
    and the :data:`_UNREAD` files beside one ``config.json``."""
    out = tmp_path / "out.spdx3.json"
    if surface in ("cli-file", "cli-folder", "library-model"):
        folder = hf_folder(tmp_path / "hf", *_UNREAD)
        target = folder if surface == "cli-folder" else folder / "model.safetensors"
        if surface == "library-model":
            generate_model_sbom(target, output_path=out)
        else:
            done = run_loom(["model", str(target), "-o", str(out)], tmp_path)
            assert done.returncode == 0, done.stderr
    elif surface == "wheel":
        staged = hf_folder(tmp_path / "staged", *_UNREAD)
        members = {f"demo/{p.name}": p.read_bytes() for p in sorted(staged.iterdir())}
        generate_wheel_sbom(
            write_model_wheel(tmp_path / "dist", members), output_path=out
        )
    else:
        project = write_model_project(tmp_path / "proj", [])
        hf_folder(project / "demo", *_UNREAD)
        if surface == "project":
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


def _listed(graph: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """The files the one model package contains as its other serialisations,
    each by its name and its element's comment."""
    by_id = {e.get("spdxId"): e for e in graph}
    [package] = [e for e in graph if e.get("type") == "ai_AIPackage"]
    [relationship] = [
        e
        for e in graph
        if e.get("type") == "Relationship"
        and e.get("from") == package["spdxId"]
        and e.get("comment") == "Other serialisations of the model, not read"
    ]
    files = [by_id[i] for i in relationship["to"]]
    assert all(
        {h["algorithm"] for h in f["verifiedUsing"]} == {"sha256", "sha512"}
        for f in files
    )
    return sorted((PurePosixPath(f["name"]).name, f["comment"]) for f in files)


@pytest.mark.parametrize("surface", _SURFACES)
def test_every_surface_lists_the_unread_serialisations_as_files_of_one_model(
    tmp_path: Path, surface: str
) -> None:
    out = _write(surface, tmp_path)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    assert _listed(graph) == _LISTED
    [package] = [e for e in graph if e.get("type") == "ai_AIPackage"]
    assert package["name"] == "model"
    assert "reader-missing" not in package.get("comment", "")
    assert_no_path(tmp_path, out.read_text(encoding="utf-8"))
    assert_spdx3_valid(out)


def test_the_info_line_is_said_once_per_model(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    project = write_model_project(tmp_path / "proj", [])
    hf_folder(project / "demo" / "one", _F.FLAX, _F.OPENVINO)  # unread (U4)
    hf_folder(project / "demo" / "two", _F.RUST_OT)
    with caplog.at_level(logging.INFO):
        generate_project_sbom(project, output_path=tmp_path / "p.json", offline=True)
    assert codes(caplog.records).count(CODE) == 2
    caplog.clear()
    with caplog.at_level(logging.INFO):
        generate_model_sbom(project / "demo" / "one", output_path=tmp_path / "m.json")
    assert codes(caplog.records).count(CODE) == 1


def _reversed_iter(
    real: Callable[..., Iterator[ModelCandidate]], calls: list[int]
) -> Callable[..., Iterator[ModelCandidate]]:
    def found(*args: Any, **kwargs: Any) -> Iterator[ModelCandidate]:
        listed = list(real(*args, **kwargs))
        calls.append(len(listed))
        return iter(listed[::-1])

    return found


def _reversed_names(
    real: Callable[[Path], list[str]], calls: list[int]
) -> Callable[[Path], list[str]]:
    def names(folder: Path) -> list[str]:
        listed = real(folder)
        calls.append(len(listed))
        return listed[::-1]

    return names


def test_the_bytes_do_not_depend_on_the_order_the_files_are_found_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    surfaces = ("project", "cli-folder", "library-model")
    first = {s: _write(s, tmp_path / "one" / s).read_bytes() for s in surfaces}
    calls: list[int] = []
    monkeypatch.setattr(
        scanner_project,
        "project_candidates",
        _reversed_iter(scanner_project.project_candidates, calls),
    )
    real_names: Callable[[Path], list[str]] = _model_named.scan_candidate_names
    for module in (_model_named, _model_folder):
        monkeypatch.setattr(
            module, "scan_candidate_names", _reversed_names(real_names, calls)
        )
    second = {s: _write(s, tmp_path / "two" / s).read_bytes() for s in surfaces}
    assert first == second
    assert calls and all(n > 1 for n in calls)  # the order really changed
    assert b"2023-11-14T22:13:20Z" in first["project"]


def test_a_wheel_groups_by_the_member_directory(tmp_path: Path) -> None:
    staged = hf_folder(tmp_path / "staged", _F.FLAX)
    members = {f"demo/{p.name}": p.read_bytes() for p in sorted(staged.iterdir())}
    members["other/flax_model.msgpack"] = members["demo/flax_model.msgpack"]
    out = tmp_path / "w.json"
    generate_wheel_sbom(write_model_wheel(tmp_path / "dist", members), output_path=out)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    names = sorted(e["name"] for e in graph if e.get("type") == "ai_AIPackage")
    assert names == ["flax_model", "model"]  # no config beside other/: its own


def test_enrich_attaches_no_serialisation_and_says_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """``loom enrich model.safetensors``: its fragment lists no file of the
    model, so the unread files beside it change neither the fragment's bytes
    nor what is said."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    folder = hf_folder(tmp_path / "hf")
    target = folder / "model.safetensors"
    alone = enrich_model(target, enrich=False)  # no Hub lookup
    before = sorted(p.name for p in folder.iterdir())
    for fmt in _UNREAD:
        put_unread(fmt, folder)
    assert sorted(p.name for p in folder.iterdir()) != before  # input changed
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="pitloom"):
        beside = enrich_model(target, enrich=False)
    assert beside == alone
    assert CODE not in codes(caplog.records)
