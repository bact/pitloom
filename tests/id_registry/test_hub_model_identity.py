# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Hugging Face model's identity is its whole repository id: two owners'
models of one name never share an spdxId, on any surface that reads one, and
``id import`` writes the key ``loom.use_model`` looks the model up by.

See also: tests/extract/remote/test_huggingface_parse.py (the id a target
names), tests/id_registry/test_surfaces_model_held_ids.py (held model ids).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest

from pitloom import loom
from pitloom.extract.remote import read_huggingface
from pitloom.id_registry import AI_PACKAGE_TYPE, IdRegistry
from tests.conformance.g7ai_surfaces import MODEL_SURFACES
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls
from tests.id_registry.surfaces_base import _run_cli

_SHA = "89abcdef0123456789abcdef0123456789abcdef"
_INFO = {"author": "acme", "sha": _SHA}


def _model(sbom: str) -> tuple[str, str]:
    """The name and spdxId of *sbom*'s one model."""
    graph = json.loads(sbom)["@graph"]
    ((name, spdx_id),) = [
        (e["name"], e["spdxId"]) for e in graph if e["type"] == AI_PACKAGE_TYPE
    ]
    return name, spdx_id


@pytest.mark.parametrize("surface", list(MODEL_SURFACES))
def test_two_owners_of_one_name_at_one_commit_get_two_ids(
    surface: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)  # an id must not name a local path
    found: dict[str, str] = {}
    names = set()
    for model_id in ("org-a/llama", "org-b/llama", "org-a/llama"):
        with _patch_hf_calls(hub_info=_INFO):
            # A Hub id, not a path: a Path would turn the slash round on Windows.
            source = cast(Path, model_id)
            sbom = MODEL_SURFACES[surface](source, tmp_path, monkeypatch)
        name, spdx_id = _model(sbom)
        names.add(name)
        assert found.setdefault(model_id, spdx_id) == spdx_id  # same every run
    first, second = found["org-a/llama"], found["org-b/llama"]
    assert first != second
    assert first.split("#")[0] != second.split("#")[0]  # nor one document
    assert names == set(found)


@pytest.mark.parametrize(
    ("source", "name"),
    [
        ("org-a/llama", "org-a/llama"),
        ("https://huggingface.co/org-a/llama", "org-a/llama"),
        (" https://huggingface.co/org-a/llama/tree/main ", "org-a/llama"),
        ("https://huggingface.co/Org-A/Llama", "Org-A/Llama"),  # as spelt
        ("https://huggingface.co/gpt2/tree/main", "gpt2"),  # no owner to add
    ],
    ids=["id", "url", "page", "case", "one-part"],
)
def test_the_name_is_the_whole_repository_id(
    source: str, name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    with _patch_hf_calls(hub_info=_INFO):
        assert read_huggingface(source).name == name


def _used(registry: Path, name: str, out: Path) -> str:
    """The id a loom run gives the model it uses as *name*."""
    with loom.run(out, id_registry=registry):
        loom.use_model(name)
    return _model(out.read_text(encoding="utf-8"))[1]


def test_id_import_keys_the_model_as_a_loom_run_looks_it_up(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    with _patch_hf_calls(hub_info=_INFO):
        sbom = MODEL_SURFACES["cli-model"](
            cast(Path, "org-a/llama"), tmp_path, monkeypatch
        )
    imported = _model(sbom)[1]
    registry = tmp_path / "r.json"
    argv = ["id", "import", "out.spdx3.json", "-o", str(registry)]
    assert _run_cli(monkeypatch, argv) == 0

    models = {
        key: entry.spdx_id
        for (type_name, key), entry in IdRegistry.load(registry).elements.items()
        if type_name == AI_PACKAGE_TYPE
    }
    assert models == {"org-a/llama": imported}
    assert _used(registry, "org-a/llama", tmp_path / "a.json") == imported
    # Neither the other owner's model nor the bare name takes the held id.
    for other in ("org-b/llama", "llama"):
        assert _used(registry, other, tmp_path / "b.json") != imported


def test_a_model_is_not_its_own_base_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another owner's base model of the same last name is a separate stub."""
    monkeypatch.chdir(tmp_path)
    with _patch_hf_calls(hub_info=_INFO, card_data={"base_model": "org-a/llama"}):
        sbom = MODEL_SURFACES["cli-model"](
            cast(Path, "org-b/llama"), tmp_path, monkeypatch
        )
    graph = json.loads(sbom)["@graph"]
    models = {e["spdxId"] for e in graph if e["type"] == AI_PACKAGE_TYPE}
    ((model, bases),) = [
        (e["from"], e["to"])
        for e in graph
        if e.get("relationshipType") == "descendantOf"
    ]
    assert model not in bases
    assert models == {model, *bases} and len(models) == 2
