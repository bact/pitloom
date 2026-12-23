# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``hasMetadata`` relationship from a model to the files beside it that
only describe it: which files, never one that is not listed, in a series of
its own, and kept apart from ``contains`` by a merge.

See also: :mod:`pitloom.assemble.spdx3._ai_member_files` (the rule) and
tests/extract/model_sidecars/test_model_sidecar_surfaces.py (each surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_merged_sbom, generate_model_sbom
from pitloom.assemble.spdx3._ai_member_files import METADATA_FILES, add_member_files
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.model_member import (
    COMPANION_ROLE,
    DIRECTORY_ROLE,
    LINK_OUT_OF_FOLDER,
    MemberFile,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._model_sidecars import SIDECAR_FILES
from tests._model_fixtures import make_hf_model_folder
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform

_MODEL = "urn:model"


def _edges(
    files: list[MemberFile], held: dict[str, str] | None = None
) -> dict[str, list[str]]:
    """Each relationship type written for a model with *files*, to the names
    of its ends: minted, or of the project's files *held* (name to id)."""
    created = datetime(2026, 1, 1, tzinfo=timezone.utc)
    ci = spdx3.CreationInfo(
        specVersion="3.0.1", created=created, createdBy=["urn:agent"]
    )
    exporter = Spdx3JsonExporter()
    ids = dict(held or {})
    model = AiModelMetadata(name="m", member_files=files)
    doc = (ci, "metadata-files", "0" * 8)
    add_member_files(model, _MODEL, ids, doc, exporter, mint=held is None)
    names = {spdx_id: name for name, spdx_id in ids.items()}
    found: dict[str, list[str]] = {}
    for rel in exporter.object_set.objects:
        if isinstance(rel, spdx3.Relationship):
            assert rel.from_ == _MODEL
            kind = str(rel.relationshipType).rsplit("/", maxsplit=1)[-1]
            assert kind not in found  # one relationship of each type here
            found[kind] = [names[str(end)] for end in rel.to]
    return found


def test_of_every_file_looked_for_two_only_describe_the_model() -> None:
    files = [MemberFile(name, COMPANION_ROLE, "0" * 64) for name in SIDECAR_FILES]
    assert _edges(files[::-1]) == {
        "contains": list(SIDECAR_FILES),
        "hasMetadata": ["config.json", "generation_config.json"],
    }
    assert METADATA_FILES < set(SIDECAR_FILES)


@pytest.mark.parametrize(
    ("name", "role"),
    [
        ("tokenizer_config.json", COMPANION_ROLE),
        ("Config.json", COMPANION_ROLE),
        ("onnx/config.json", COMPANION_ROLE),
        ("config.json", DIRECTORY_ROLE),
        ("tiny.mlpackage/config.json", DIRECTORY_ROLE),
    ],
)
def test_any_other_file_is_contained_and_no_metadata(name: str, role: str) -> None:
    assert _edges([MemberFile(name, role, "0" * 64)]) == {"contains": [name]}


def test_a_file_the_distribution_does_not_list_is_named_by_neither() -> None:
    config = MemberFile("config.json", COMPANION_ROLE, "0" * 64)
    linked = MemberFile(
        "generation_config.json", COMPANION_ROLE, unmeasured=LINK_OUT_OF_FOLDER
    )
    held = {"config.json": "urn:c", "generation_config.json": "urn:g"}
    only = {"contains": ["config.json"], "hasMetadata": ["config.json"]}
    assert _edges([config, linked], held) == only
    assert not _edges([config], {"other.json": "urn:o"})


_LFS_POINTER = (
    b"version https://git-lfs.github.com/spec/v1\n"
    b"oid sha256:" + b"0" * 64 + b"\nsize 12\n"
)


@pytest.mark.parametrize(
    "content",
    [b'{"port": 80}', b"{", _LFS_POINTER],
    ids=["another-program", "broken", "lfs-pointer"],
)
def test_the_file_name_decides_and_not_what_the_file_holds(
    tmp_path: Path, content: bytes
) -> None:
    """The rule is by name, as for ``contains``: a lone model beside a
    ``config.json`` that is no model's config, or gives nothing."""
    folder = make_hf_model_folder(tmp_path / "hf")
    for path in folder.iterdir():
        if path.name != "model.safetensors":
            path.unlink()
    (folder / "config.json").write_bytes(content)
    text = generate_model_sbom(folder / "model.safetensors")
    [contains] = _relationships(text, "contains")
    [metadata] = _relationships(text, "hasMetadata")
    assert contains["to"] == metadata["to"]


def _relationships(text: str, kind: str) -> list[dict[str, Any]]:
    graph = json.loads(text)["@graph"]
    return [e for e in graph if e.get("relationshipType") == kind]


@pytest.mark.parametrize("copies", ["same", "relabelled"])
def test_a_merge_keeps_the_two_relationships_apart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, copies: str
) -> None:
    """The hardest case: ``config.json`` is the one file beside the model,
    so the two have the same ends and differ in the type alone."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    folder = make_hf_model_folder(tmp_path / "hf")
    for path in folder.iterdir():
        if path.name not in ("config.json", "model.safetensors"):
            path.unlink()
    merged = tmp_path / "in"
    merged.mkdir()
    text = generate_model_sbom(folder / "model.safetensors")
    (merged / "a.json").write_text(text, encoding="utf-8")
    for kind in ("contains", "hasMetadata"):
        assert len(_relationships(text, kind)) == 1
    if copies == "relabelled":  # the same edges stated again, by other ids
        text = text.replace("#Relationship-m", "#Relationship-z")
        assert "#Relationship-zetadata-1" in text and "#Relationship-zember-1" in text
    (merged / "b.json").write_text(text, encoding="utf-8")
    out = tmp_path / "merged.spdx3.json"
    generate_merged_sbom(merged, output_path=out)
    result = out.read_text(encoding="utf-8")
    [contains] = _relationships(result, "contains")
    [metadata] = _relationships(result, "hasMetadata")
    assert (contains["from"], contains["to"]) == (metadata["from"], metadata["to"])
    assert contains["comment"] == "Configuration and tokenizer files of the model"
    assert metadata["comment"] == "Configuration files that describe the model"
    assert_spdx3_valid(out)
