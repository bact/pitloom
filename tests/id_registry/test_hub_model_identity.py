# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Hugging Face model's identity is its whole repository id: two owners'
models of one name never share an spdxId, on any surface that reads one, and
``id import`` writes the key ``loom.use_model`` looks the model up by. A base
model's stub is named, seeded and keyed by the same rule
(``pitloom.core.base_model.hub_model_name``) as that model read directly.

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
from pitloom.assemble import generate_model_sbom
from pitloom.extract.remote import read_huggingface
from pitloom.id_registry import AI_PACKAGE_TYPE, IdRegistry
from tests._author_routes import CREATED
from tests.conformance.g7ai_surfaces import MODEL_SURFACES
from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls
from tests.id_registry.surfaces_base import _run_cli

_SHA = "89abcdef0123456789abcdef0123456789abcdef"
_INFO = {"author": "acme", "sha": _SHA}


def _models(sbom: str) -> dict[str, str]:
    """The name -> spdxId of every model package of *sbom*."""
    graph = json.loads(sbom)["@graph"]
    return {e["name"]: e["spdxId"] for e in graph if e["type"] == AI_PACKAGE_TYPE}


def _model(sbom: str) -> tuple[str, str]:
    """The name and spdxId of *sbom*'s one model."""
    ((name, spdx_id),) = _models(sbom).items()
    return name, spdx_id


def _held(monkeypatch: pytest.MonkeyPatch, sbom: str, registry: Path) -> dict[str, str]:
    """``id import`` of *sbom* into *registry*: its model keys -> ids."""
    Path("imported.json").write_text(sbom, encoding="utf-8")
    argv = ["id", "import", "imported.json", "-o", str(registry)]
    assert _run_cli(monkeypatch, argv) == 0
    return {
        key: entry.spdx_id
        for (type_name, key), entry in IdRegistry.load(registry).elements.items()
        if type_name == AI_PACKAGE_TYPE
    }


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
    assert _held(monkeypatch, sbom, registry) == {"org-a/llama": imported}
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


_OWNERS = ("org-a/llama", "org-b/llama", "org-c/llama")
_TWO_BASES = {"base_model": ["org-a/llama", "org-c/llama"]}

#: Surface -> a second run of ``org-b/llama`` with the registry *r*.
_WITH_REGISTRY = {
    "library": lambda r, mp: generate_model_sbom(
        "org-b/llama", creation_metadata=CREATED, id_registry=r
    ),
    "cli-model": lambda r, mp: _again(mp, "model", r),
    "cli-generate": lambda r, mp: _again(mp, "generate", r),
}


def _again(monkeypatch: pytest.MonkeyPatch, command: str, registry: Path) -> str:
    argv = [command, "org-b/llama", "-o", "again.json", "--id-registry", str(registry)]
    assert _run_cli(monkeypatch, argv) == 0
    return Path("again.json").read_text(encoding="utf-8")


@pytest.mark.parametrize("surface", list(MODEL_SURFACES))
def test_two_owners_base_models_of_one_name_are_two_stubs(
    surface: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``org-b/llama`` based on ``org-a/llama`` and ``org-c/llama``: three
    packages named whole, three ids, all three held by ``id import`` (none
    ``registry-key-ambiguous``) and given again by a run with the registry."""
    monkeypatch.chdir(tmp_path)
    with _patch_hf_calls(hub_info=_INFO, card_data=_TWO_BASES):
        sbom = MODEL_SURFACES[surface](cast(Path, "org-b/llama"), tmp_path, monkeypatch)
    models = _models(sbom)
    assert sorted(models) == list(_OWNERS)
    assert len(set(models.values())) == len(_OWNERS)
    registry = tmp_path / "r.json"
    assert _held(monkeypatch, sbom, registry) == models
    with _patch_hf_calls(hub_info=_INFO, card_data=_TWO_BASES):
        again = _WITH_REGISTRY[surface](registry, monkeypatch)
    assert _models(again) == models


@pytest.mark.parametrize(
    "stated",
    ["org-a/llama", "https://huggingface.co/org-a/llama"],
    ids=["id", "page"],
)
def test_a_base_models_stub_is_named_as_the_model_read_directly(
    stated: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two routes to ``org-a/llama``, a stub of ``org-b/llama``'s base and the
    model itself: one name, one spdxId seed, one registry key."""
    monkeypatch.chdir(tmp_path)
    run = MODEL_SURFACES["cli-model"]
    with _patch_hf_calls(hub_info=_INFO, card_data={"base_model": stated}):
        stubbed = run(cast(Path, "org-b/llama"), tmp_path, monkeypatch)
    with _patch_hf_calls(hub_info=_INFO):
        direct = run(cast(Path, "org-a/llama"), tmp_path, monkeypatch)
    seeds = []
    for i, (sbom, count) in enumerate(((stubbed, 2), (direct, 1))):
        models = _models(sbom)
        # Keyed by the name: the stub's key is the scanned model's key.
        assert _held(monkeypatch, sbom, tmp_path / f"{i}.json") == models
        assert len(models) == count  # the counts per route
        seeds.append(models["org-a/llama"].split("#")[1])
    assert seeds == ["AIPackage-org-a%2Fllama-1"] * 2
