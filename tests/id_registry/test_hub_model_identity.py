# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Hugging Face model's identity is its whole repository id: two owners'
models of one name never share an spdxId, on any surface that reads one, and
``id import`` writes the key ``loom.use_model`` looks the model up by, and
never a base-model stub under the name of the model it stands for. The id is
the one given, as the Hub spells it, and a key is that id in lower case, so
one model is one identity however its case is typed; a model the Hub has
moved keeps the id given, whether or not the Hub answers.

See also: tests/extract/remote/test_huggingface_parse.py (the id a target
names), tests/id_registry/test_surfaces_model_held_ids.py (held model ids).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import cast
from unittest.mock import patch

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
#: What the Hub answers when it names the model asked for ``org-a/llama``,
#: and what each ``INFO:`` of an id typed otherwise says.
_NAMED = {**_INFO, "id": "org-a/llama"}
_RENAMED = "the Hub names this model "
_CASE_LINE = "in another letter case; named as the Hub spells it"
#: A model the Hub has moved, asked for as ``gpt2`` (a one-part id is read
#: from a page URL only: bare, it is a path).
_MOVED = {**_INFO, "id": "openai-community/gpt2"}
_GPT2 = cast(Path, "https://huggingface.co/gpt2/tree/main")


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
@pytest.mark.parametrize("named", [None, "", "a/b--c", 7], ids=repr)
def test_the_name_is_the_whole_repository_id(
    source: str,
    name: str,
    named: object,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """As typed when the Hub gives no id, or an answer that is none."""
    monkeypatch.chdir(tmp_path)
    info = dict(_INFO) if named is None else {**_INFO, "id": named}
    caplog.set_level(logging.INFO, logger="pitloom")
    with _patch_hf_calls(hub_info=info):
        meta = read_huggingface(source)
    assert (meta.name, meta.url) == (name, f"https://huggingface.co/{name}")
    assert not [m for m in caplog.messages if _RENAMED in m]


@pytest.mark.parametrize("surface", list(MODEL_SURFACES))
@pytest.mark.parametrize(
    "typed",
    ["Org-A/Llama", "http://hf.co/ORG-A/llama/tree/main"],
    ids=["case", "url"],
)
def test_one_model_is_one_sbom_however_its_case_is_typed(
    surface: str,
    typed: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An id typed in another letter case is named as the Hub spells it:
    the name, the URL, the document and every spdxId are that id's, and one
    ``INFO:`` says so."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")  # one creation time
    caplog.set_level(logging.INFO, logger="pitloom")
    sboms, said = [], []
    for source in ("org-a/llama", typed):
        caplog.clear()
        with _patch_hf_calls(hub_info=_NAMED):
            sboms.append(
                MODEL_SURFACES[surface](cast(Path, source), tmp_path, monkeypatch)
            )
        said.append(
            [
                (r.getMessage(), getattr(r, "pitloom_code", None))
                for r in caplog.records
                if _RENAMED in r.getMessage()
            ]
        )
    assert _model(sboms[0])[0] == "org-a/llama"
    assert typed not in sboms[1] and sboms[1] == sboms[0]
    page = "https://huggingface.co/" + typed.split("hf.co/")[-1].split("/tree")[0]
    line = f"URL={page}: {_RENAMED}https://huggingface.co/org-a/llama, {_CASE_LINE}"
    assert said == [[], [(line, "url-moved/hub-id-case")]]


@contextmanager
def _hub_answers(info: dict[str, str]) -> Generator[None, None, None]:
    """Patch the Hub to answer ``model_info()`` with *info*; ``{}`` is what
    a failed request gives (no id, no commit)."""
    with _patch_hf_calls(hub_info=info):
        if not info:
            with patch(
                "pitloom.extract.remote.huggingface_fetch._load_model_info",
                return_value={},
            ):
                yield
        else:
            yield


def _model_page(sbom: str) -> list[str]:
    """The model page URLs of *sbom*'s one model."""
    graph = json.loads(sbom)["@graph"]
    ((model,),) = [[e for e in graph if e["type"] == AI_PACKAGE_TYPE]]
    return [
        locator
        for ref in model.get("externalRef", [])
        if ref.get("externalRefType") == "altWebPage"
        for locator in ref["locator"]
    ]


@pytest.mark.parametrize("surface", list(MODEL_SURFACES))
def test_a_moved_model_keeps_the_name_given_whether_or_not_the_hub_answers(
    surface: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``gpt2`` is ``openai-community/gpt2`` on the Hub: an answer that
    names no id at the same commit gives the same SBOM, a failed request
    the same name and URL (its document id and spdxIds follow the commit,
    which it has none of), and one ``WARNING:`` names the new id."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    caplog.set_level(logging.INFO, logger="pitloom")
    sboms, said = [], []
    for info in (_MOVED, _INFO, {}):
        caplog.clear()
        with _hub_answers(info):
            sboms.append(MODEL_SURFACES[surface](_GPT2, tmp_path, monkeypatch))
        said.append(
            [
                (r.getMessage(), getattr(r, "pitloom_code", None))
                for r in caplog.records
                if _RENAMED in r.getMessage()
            ]
        )
    assert _model(sboms[0])[0] == "gpt2"
    assert "openai-community" not in sboms[0] and sboms[0] == sboms[1]
    assert {_model(sbom)[0] for sbom in sboms} == {"gpt2"}
    assert [_model_page(sbom) for sbom in sboms] == [
        ["https://huggingface.co/gpt2"]
    ] * 3
    line = (
        "URL=https://huggingface.co/gpt2: named by the id as given; "
        f"{_RENAMED}by another id, https://huggingface.co/openai-community/gpt2"
    )
    assert said == [[(line, "url-moved/hub-id")], [], []]


@pytest.mark.parametrize("surface", list(MODEL_SURFACES))
def test_a_one_part_id_is_named_as_typed_whether_or_not_the_hub_answers(
    surface: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``GPT2`` is kept as typed, as its ID registry key is: when the Hub
    spells it ``gpt2``, names it ``openai-community/gpt2`` or gives no id
    (one SBOM at one commit), and when the request fails."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    typed = cast(Path, "https://huggingface.co/GPT2/tree/main")
    sboms = []
    for info in ({**_INFO, "id": "gpt2"}, _MOVED, _INFO, {}):
        with _hub_answers(info):
            sboms.append(MODEL_SURFACES[surface](typed, tmp_path, monkeypatch))
    assert sboms[0] == sboms[1] == sboms[2]
    assert {_model(sbom)[0] for sbom in sboms} == {"GPT2"}
    assert [_model_page(sbom) for sbom in sboms] == [
        ["https://huggingface.co/GPT2"]
    ] * 4


@pytest.mark.parametrize(
    "info", [_MOVED, _INFO, {}], ids=["online", "no-id", "request-failed"]
)
def test_a_moved_model_is_one_registry_key_whether_or_not_the_hub_answers(
    info: dict[str, str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``id import`` keys the model by the id given, which a loom run that
    uses it by that id finds."""
    monkeypatch.chdir(tmp_path)
    with _hub_answers(info):
        sbom = MODEL_SURFACES["cli-model"](_GPT2, tmp_path, monkeypatch)
    imported = _model(sbom)[1]
    registry = tmp_path / "r.json"
    argv = ["id", "import", "out.spdx3.json", "-o", str(registry)]
    assert _run_cli(monkeypatch, argv) == 0
    assert _held_models(registry) == {"gpt2": imported}
    assert _used(registry, "gpt2", tmp_path / "a.json") == imported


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


def test_a_hub_id_is_one_registry_key_in_any_letter_case(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """With no id from the Hub the SBOM names the model as typed; ``id
    import``, ``-e`` and a loom run still key it in lower case, and a name
    with no owner is kept as given."""
    monkeypatch.chdir(tmp_path)
    with _patch_hf_calls(hub_info=_INFO):
        sbom = MODEL_SURFACES["cli-model"](
            cast(Path, "Org-A/Llama"), tmp_path, monkeypatch
        )
    name, imported = _model(sbom)
    assert name == "Org-A/Llama"
    registry = tmp_path / "r.json"
    argv = ["id", "import", "out.spdx3.json", "-o", str(registry)]
    assert _run_cli(monkeypatch, argv) == 0
    assert _held_models(registry) == {"org-a/llama": imported}
    for spelling in ("org-a/llama", "Org-A/Llama", "ORG-A/LLAMA"):
        assert _used(registry, spelling, tmp_path / "a.json") == imported
    assert _used(registry, "org-b/llama", tmp_path / "b.json") != imported

    pins = tmp_path / "pins.json"
    (tmp_path / "src").mkdir()
    capsys.readouterr()
    argv = ["id", "generate", "-o", str(pins), "src"]
    for pin in ("Org-B/Llama", "Llama"):
        argv += ["-e", f"{pin}:{AI_PACKAGE_TYPE}"]
    assert _run_cli(monkeypatch, argv) == 0
    assert "INFO: ID registry: -e Org-B/Llama stored as org-b/llama" in (
        capsys.readouterr().err
    )
    held = _held_models(pins)
    assert set(held) == {"org-b/llama", "Llama"}
    assert _used(pins, "ORG-B/LLAMA", tmp_path / "c.json") == held["org-b/llama"]
    assert _used(pins, "llama", tmp_path / "d.json") != held["Llama"]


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


def test_a_harvest_keys_a_hub_id_in_lower_case() -> None:
    """A library caller's object set, as ``id import`` and a loom run do."""
    namespace = "https://ids.example/ns"
    registry = IdRegistry(namespace=namespace)
    objects = spdx3.SHACLObjectSet()
    for number, name in enumerate(("Org-A/Llama", "Llama"), 1):
        objects.add(
            spdx3.ai_AIPackage(spdxId=f"{namespace}#AIPackage-m-{number}", name=name)
        )
    registry.harvest(objects)
    assert sorted(registry.elements) == [
        (AI_PACKAGE_TYPE, "Llama"),  # no owner: as given
        (AI_PACKAGE_TYPE, "org-a/llama"),
    ]
