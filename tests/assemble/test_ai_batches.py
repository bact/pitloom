# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the recognised-not-read tier adds moves no other element's id: the
models it lists (built after every other element:
:mod:`pitloom.assemble.spdx3._ai_batches`), the files it lists under a read
model and the files it mints (their own series:
:mod:`pitloom.assemble.spdx3._ai_contained_files`). With the tier's
additions patched out, every element left has the id and content it has
with them.

See also: tests/assemble/test_ai_variants.py (the same for ``hasVariant``).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.assemble.spdx3 import _document_model
from pitloom.assemble.spdx3._ai_batches import is_recognised_only
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.extract import scanner
from tests._model_fixtures import copy_directory_fixture, write_model_project
from tests.extract.model_grouping._grouping_fixtures import (
    hf_folder,
    put_read,
    put_unread,
)

pytestmark = pytest.mark.platform

_F = AiModelFormat


def _by_id(path: Path) -> dict[str, dict[str, Any]]:
    graph = json.loads(path.read_text(encoding="utf-8"))["@graph"]
    return {e.get("spdxId") or json.dumps(e, sort_keys=True): e for e in graph}


def _kept(before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    """What of *before* (an element) *after* lacks or changed: a list may
    grow, and a file element may gain a ``comment``."""
    problems = [
        key
        for key, value in before.items()
        if not (
            after.get(key) == value
            or (
                isinstance(value, list)
                and isinstance(after.get(key), list)
                and all(v in after[key] for v in value)
            )
        )
    ]
    allowed = {"comment"} if before.get("type") == "software_File" else set()
    return problems + sorted(set(after) - set(before) - allowed)


def _assert_only_added(before: Path, after: Path) -> int:
    """Every element of *before* is in *after* by id, as it was; the number
    *after* adds."""
    old, new = _by_id(before), _by_id(after)
    assert {k: _kept(v, new[k]) for k, v in old.items() if k in new} == dict.fromkeys(
        [k for k in old if k in new], []
    )
    assert sorted(set(old) - set(new)) == []
    return len(new) - len(old)


def _project(tmp_path: Path) -> Path:
    """A project whose models are, by path: ``a/model.xml`` (an OpenVINO IR
    and its ``model.bin``, recognised, not read: its name ``model`` is the
    read ones'; TensorFlow Lite was this case until its reader, choice U4),
    ``b/tiny.mlpackage`` (a model directory) and ``m/`` (``model.safetensors``,
    its tokenizer files and a Flax file beside a Hugging Face config), then
    ``z/model.onnx``."""
    project = write_model_project(tmp_path / "proj", [])
    demo = project / "demo"
    put_unread(_F.OPENVINO, demo / "a").rename(demo / "a" / "model.xml")
    (demo / "a" / "openvino_model.bin").rename(demo / "a" / "model.bin")
    copy_directory_fixture(_F.COREML_PACKAGE, demo / "b")
    hf_folder(demo / "m", _F.FLAX)
    put_read(_F.ONNX, demo / "z", "model.onnx")
    return project


def _no_tier(patched: pytest.MonkeyPatch) -> None:
    """Patch out what the tier adds to a project's SBOM: the files listed
    under a read model, and the models recognised, not read."""
    found = scanner.discover_ai_models

    def read_only(*args: Any, **kwargs: Any) -> list[AiModelMetadata]:
        return [m for m in found(*args, **kwargs) if not is_recognised_only(m)]

    patched.setattr(scanner, "attach_planned", lambda *_: None)
    patched.setattr(scanner, "discover_ai_models", read_only)


def test_a_project_keeps_every_id_the_tier_does_not_add(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    project = _project(tmp_path)
    after, before = tmp_path / "after.json", tmp_path / "before.json"
    generate_project_sbom(project, output_path=after, offline=True)
    with monkeypatch.context() as patched:
        _no_tier(patched)
        generate_project_sbom(project, output_path=before, offline=True)
    added = _assert_only_added(before, after)
    names = {e.get("name") for e in _by_id(after).values()}
    assert {"tiny", "model"} <= names and added > 4  # the input really differs
    kinds = {e.get("type") for k, e in _by_id(after).items() if k not in _by_id(before)}
    assert "ai_AIPackage" in kinds and "Relationship" in kinds


def test_loom_model_keeps_every_id_the_tier_does_not_add(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``loom model model.safetensors`` beside its tokenizer files, a Flax
    file and a Core ML package: the files it mints for them, and their
    ``contains``, are in their own series."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    folder = hf_folder(tmp_path / "hf", _F.FLAX)
    copy_directory_fixture(_F.COREML_PACKAGE, folder)
    after, before = tmp_path / "after.json", tmp_path / "before.json"
    generate_model_sbom(folder / "model.safetensors", output_path=after)
    with monkeypatch.context() as patched:
        patched.setattr(_document_model, "add_companion_files", lambda *_, **__: None)
        generate_model_sbom(folder / "model.safetensors", output_path=before)
    assert _assert_only_added(before, after) >= 4  # files and one relationship
