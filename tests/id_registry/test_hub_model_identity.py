# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Hugging Face model's identity is its whole repository id: two owners'
models of one name never share an spdxId, on any surface that reads one, and
``id import`` writes the key ``loom.use_model`` looks the model up by, and
never a base-model stub under the name of the model it stands for.

See also: tests/extract/remote/test_huggingface_parse.py (the id a target
names), tests/id_registry/test_surfaces_model_held_ids.py (held model ids).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom import loom
from pitloom.core.model_stub import BASE_MODEL_REF_COMMENT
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


_BASE, _TUNED = "org-a/llama", "org-b/llama"


def _import_model(
    model_id: str, base: str | None, registry: Path, mp: pytest.MonkeyPatch
) -> dict[str, str]:
    """Generate *model_id*'s SBOM (its card naming *base*) and import it
    into *registry*; the spdxId of each model in the SBOM, by name."""
    card = {"license": "mit"} if base is None else {"base_model": base}
    with _patch_hf_calls(hub_info=_INFO, card_data=card):
        sbom = MODEL_SURFACES["cli-model"](cast(Path, model_id), registry.parent, mp)
    assert _run_cli(mp, ["id", "import", "out.spdx3.json", "-o", str(registry)]) == 0
    graph = json.loads(sbom)["@graph"]
    return {e["name"]: e["spdxId"] for e in graph if e["type"] == AI_PACKAGE_TYPE}


def _held_models(registry: Path) -> dict[str, str]:
    return {
        key: entry.spdx_id
        for (type_name, key), entry in IdRegistry.load(registry).elements.items()
        if type_name == AI_PACKAGE_TYPE
    }


@pytest.mark.parametrize("tuned_first", [False, True], ids=["base-first", "stub-first"])
def test_a_base_model_stub_never_takes_the_base_models_entry(
    tuned_first: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``id import`` of a model whose card names a base model: the stub
    (named as the base model, in the tuned model's document) is written
    under no key and said in no line, whichever SBOM is imported first."""
    monkeypatch.chdir(tmp_path)
    registry = tmp_path / "r.json"
    steps = [(_BASE, None), (_TUNED, _BASE)]
    real: dict[str, str] = {}
    for model_id, base in reversed(steps) if tuned_first else steps:
        capsys.readouterr()
        ids = _import_model(model_id, base, registry, monkeypatch)
        real[model_id] = ids[model_id]
        if base is not None:
            stub = ids[base]  # the SBOM does hold the stub, by the base's name
            assert stub != ids[model_id] and stub.split("#")[0] in ids[model_id]
            assert f"model {base} " not in capsys.readouterr().err
            assert stub not in _held_models(registry).values()
        assert _held_models(registry) == real
    assert _used(registry, _BASE, tmp_path / "a.json") == real[_BASE]
    assert _used(registry, _TUNED, tmp_path / "b.json") == real[_TUNED]


def test_a_harvest_leaves_a_base_model_stub_out_and_reserves_its_id() -> None:
    """A run's harvest too (a library caller's object set), enriched or not."""
    namespace = "https://ids.example/ns"
    registry = IdRegistry(namespace=namespace)
    marked = spdx3.ExternalRef(comment=BASE_MODEL_REF_COMMENT)
    objects = spdx3.SHACLObjectSet()
    for number, refs in ((1, []), (2, [marked]), (3, [marked])):
        package = spdx3.ai_AIPackage(
            spdxId=f"{namespace}#AIPackage-m-{number}",
            name="org-a/llama" if number < 3 else "org-c/other",
            externalRef=refs,
        )
        if number == 3:
            package.description = "enriched"
        objects.add(package)
    registry.harvest(objects)
    assert {key: e.spdx_id for key, e in registry.elements.items()} == {
        (AI_PACKAGE_TYPE, "org-a/llama"): f"{namespace}#AIPackage-m-1"
    }  # the stub of the same name makes the key neither ambiguous nor its own
    assert registry.id_counters["AIPackage-m"] == 3
