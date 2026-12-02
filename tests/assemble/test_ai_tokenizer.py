# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model's tokenizer in the SBOM (:mod:`pitloom.assemble.spdx3._ai_tokenizer`):
``tokenizer.*`` hyperparameters, and the tokenizer files as ``software_File``
elements the model package ``contains``, on every surface.

See also: tests/extract/test_tokenizer_facts.py (the record),
tests/extract/test_hf_sidecar.py (the surfaces for the config files).
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.assemble.spdx3._ai_tokenizer import (
    add_tokenizer_files,
    tokenizer_hyperparameters,
)
from pitloom.assemble.spdx3.ai import add_ai_models
from pitloom.core.ai_metadata import AiModelFormatInfo, AiModelMetadata
from pitloom.core.models import generate_spdx_id
from pitloom.core.tokenizer_metadata import SpecialToken, TokenizerFile, TokenizerInfo
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from tests._loom_child import run_loom
from tests._model_fixtures import make_hf_folder, write_model_project
from tests._spdx3_validate import assert_spdx3_valid
from tests.assemble.conftest import _DOC_NAME, _DOC_UUID, _make_ci
from tests.extract.conftest import make_hook, staged_sbom

pytestmark = pytest.mark.platform

_GGUF = Path(__file__).resolve().parents[1] / "fixtures" / "aimodels" / "gguf"
#: What the fixture's tokenizer files state, as the SBOM's hyperparameters.
_FIXTURE_KEYS = {
    "tokenizer.added_token_count": "2",
    "tokenizer.bos_token": "<|endoftext|>",
    "tokenizer.class": "GPT2Tokenizer",
    "tokenizer.eos_token": "<|endoftext|>",
    "tokenizer.merge_count": "4",
    "tokenizer.model_max_length": "1024",
    "tokenizer.model_type": "BPE",
    "tokenizer.pre_tokenizer": "ByteLevel",
    "tokenizer.special_token_count": "1",
    "tokenizer.unk_token": "<|endoftext|>",
    "tokenizer.vocab_size": "14",
}
_FILES = ("tokenizer.json", "tokenizer_config.json")


def _graph(out: Path) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    return graph


def _of_type(graph: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    return [e for e in graph if e.get("type") == kind]


def _hyperparameters(graph: list[dict[str, Any]]) -> list[tuple[str, str]]:
    [package] = _of_type(graph, "ai_AIPackage")
    return [(e["key"], e["value"]) for e in package["ai_hyperparameter"]]


def _surface_sbom(surface: str, tmp_path: Path) -> Path:
    """The SBOM *surface* writes for a model beside the fixture's files."""
    out = tmp_path / "out.spdx3.json"
    if surface in ("cli-model", "library-model"):
        model = make_hf_folder(tmp_path / "hf") / "model.safetensors"
        if surface == "cli-model":
            done = run_loom(["model", str(model), "-o", str(out)], tmp_path)
            assert done.returncode == 0, done.stderr
        else:
            generate_model_sbom(model, output_path=out)
        return out
    project = write_model_project(tmp_path / "proj", [])
    make_hf_folder(project / "demo")
    if surface == "library-project":
        generate_project_sbom(project, output_path=out, offline=True)
        return out
    build_data: dict[str, Any] = {}
    hook = make_hook(str(project), {})
    hook.initialize("standard", build_data)
    staged = staged_sbom(build_data)
    assert staged is not None
    shutil.copyfile(staged, out)
    hook.finalize("standard", build_data, "")
    return out


@pytest.mark.parametrize(
    "surface", ["cli-model", "library-model", "library-project", "hook"]
)
def test_every_surface_writes_the_tokenizer(tmp_path: Path, surface: str) -> None:
    out = _surface_sbom(surface, tmp_path)
    graph = _graph(out)
    entries = _hyperparameters(graph)
    assert entries == sorted(entries)  # sorted by key, with the other entries
    assert {k: v for k, v in entries if k.startswith("tokenizer.")} == _FIXTURE_KEYS
    assert ("vocab_size", "50257") in entries  # config.json's, a different fact
    prefix = "" if surface.endswith("model") else "demo/"
    files = {f["name"]: f for f in _of_type(graph, "software_File")}
    if surface.endswith("model"):  # a model on its own has no file elements
        assert set(files) == {f"{prefix}{name}" for name in _FILES}
    for name in _FILES:  # a project has them as its files already
        data = (tmp_path / ("hf" if prefix == "" else "proj/demo") / name).read_bytes()
        hashes = {
            h["algorithm"]: h["hashValue"]
            for h in files[prefix + name]["verifiedUsing"]
        }
        assert hashes == {
            "sha256": hashlib.sha256(data).hexdigest(),
            "sha512": hashlib.sha512(data).hexdigest(),
        }
    # One `contains` of the package to the tokenizer files; ends by type.
    [package] = _of_type(graph, "ai_AIPackage")
    [rel] = [
        r
        for r in _of_type(graph, "Relationship")
        if r["from"] == package["spdxId"]
        and r["relationshipType"] == "contains"
        and r.get("comment") == "Tokenizer files of the model"
    ]
    by_id = {e["spdxId"]: e for e in graph if "spdxId" in e}
    assert [by_id[t]["name"] for t in rel["to"]] == [prefix + n for n in _FILES]
    assert {by_id[t]["type"] for t in rel["to"]} == {"software_File"}
    assert len([f for f in files if f.endswith("tokenizer.json")]) == 1  # one element
    assert str(tmp_path) not in out.read_text(encoding="utf-8")
    assert_spdx3_valid(out)


@pytest.mark.parametrize("surface", ["library-model", "library-project"])
def test_the_sbom_is_byte_identical_in_another_place(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, surface: str
) -> None:
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    sboms = []
    for place in ("one/a", "two/deeper/b"):
        root = tmp_path / place
        if surface == "library-model":
            sboms.append(
                generate_model_sbom(make_hf_folder(root) / "model.safetensors")
            )
        else:
            project = write_model_project(root, [])
            make_hf_folder(project / "demo")
            sboms.append(generate_project_sbom(project, offline=True))
    assert sboms[0] == sboms[1]
    assert "tokenizer.vocab_size" in sboms[0]  # not vacuous
    assert str(tmp_path) not in sboms[0]


@pytest.mark.parametrize(
    ("name", "expected", "absent"),
    [
        (
            "ggml-vocab-phi-3",
            {
                "tokenizer.model_type": "llama",
                "tokenizer.pre_tokenizer": "default",
                "tokenizer.vocab_size": "32064",
                "tokenizer.bos_token_id": "1",
                "tokenizer.eos_token_id": "32000",
                "tokenizer.unk_token_id": "0",
                "tokenizer.pad_token_id": "32000",
            },
            ("tokenizer.merge_count", "tokenizer.class"),
        ),
        ("stories260K", {"tokenizer.vocab_size": "512"}, ("tokenizer.pre_tokenizer",)),
    ],
)
def test_a_gguf_vocabulary_is_written_and_has_no_file_element(
    tmp_path: Path, name: str, expected: dict[str, str], absent: tuple[str, ...]
) -> None:
    out = tmp_path / "out.json"
    generate_model_sbom(_GGUF / f"{name}.gguf", output_path=out)
    graph = _graph(out)
    found = {k: v for k, v in _hyperparameters(graph) if k.startswith("tokenizer.")}
    assert {k: v for k, v in found.items() if k in expected} == expected
    assert not [k for k in absent if k in found]  # absent stays absent
    assert _of_type(graph, "software_File") == []
    assert_spdx3_valid(out)


def test_no_tokenizer_writes_nothing(tmp_path: Path) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    for name in _FILES:
        (folder / name).unlink()
    out = tmp_path / "out.json"
    generate_model_sbom(folder / "model.safetensors", output_path=out)
    graph = _graph(out)
    assert not [k for k, _ in _hyperparameters(graph) if k.startswith("tokenizer.")]
    assert _of_type(graph, "software_File") == []
    assert [r for r in _of_type(graph, "Relationship") if "Tokenizer" in str(r)] == []


def test_a_tokenizer_fact_never_shares_a_key_with_a_hyperparameter() -> None:
    info = TokenizerInfo(tokenizer_class="Y", vocab_size=0)
    meta = AiModelMetadata(
        tokenizer=info,
        hyperparameters={"tokenizer.class": "X"},  # the model's own
    )
    assert tokenizer_hyperparameters(meta) == [("tokenizer.vocab_size", "0")]
    assert tokenizer_hyperparameters(AiModelMetadata()) == []


def _tokenized(name: str, directory: str | None) -> AiModelMetadata:
    return AiModelMetadata(
        name=name,
        format_info=AiModelFormatInfo(
            file_name=f"{name}.bin",
            file_path_relative=None if directory is None else f"{directory}/{name}.bin",
        ),
        tokenizer=TokenizerInfo(
            special_tokens=(SpecialToken("bos", token_id=1),),
            files=(
                TokenizerFile("vocab.json"),  # found, not hashed
                TokenizerFile("tokenizer.json", "ab" * 32, "cd" * 64),
            ),
        ),
    )


def test_a_project_route_reuses_its_files_and_mints_none() -> None:
    """A project, wheel or hook (``add_ai_models``) reuses a file element its
    distribution has and claims no other: a file it does not ship is left
    out of ``contains``; the tokenizer facts are written all the same."""
    exporter = Spdx3JsonExporter()
    ci = _make_ci()
    main = spdx3.software_Package(
        spdxId=generate_spdx_id("Package", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID),
        name="main",
        creationInfo=ci,
    )
    exporter.add_package(main)
    known = {"pkg/tokenizer.json": "urn:known-file"}  # a project's own element
    add_ai_models(
        [_tokenized("a", "pkg"), _tokenized("b", "pkg"), _tokenized("c", None)],
        require_spdx_id(main),
        known,
        ci,
        _DOC_NAME,
        _DOC_UUID,
        exporter,
    )
    graph = json.loads(exporter.to_json())["@graph"]
    assert _of_type(graph, "software_File") == []  # none minted
    assert known == {"pkg/tokenizer.json": "urn:known-file"}
    ends = [
        r["to"]
        for r in _of_type(graph, "Relationship")
        if r.get("comment") == "Tokenizer files of the model"
    ]
    assert ends == [["urn:known-file"], ["urn:known-file"]]  # a, b; c has none
    assert _hyperparameters_all(graph).count(("tokenizer.bos_token_id", "1")) == 3


def test_a_standalone_model_mints_and_shares_its_files() -> None:
    """``mint=True`` (``loom model``, ``generate_model_sbom``): a file not in
    the document gets one element, shared by a second model beside it; no
    digest is not no file (``vocab.json``)."""
    exporter = Spdx3JsonExporter()
    doc = (_make_ci(), _DOC_NAME, _DOC_UUID)
    ids: dict[str, str] = {}
    for name in ("a", "b"):
        add_tokenizer_files(
            _tokenized(name, None), f"urn:{name}", ids, doc, exporter, mint=True
        )
    graph = json.loads(exporter.to_json())["@graph"]
    files = {f["name"]: f for f in _of_type(graph, "software_File")}
    assert sorted(files) == sorted(ids) == ["tokenizer.json", "vocab.json"]
    assert "verifiedUsing" not in files["vocab.json"]
    assert files["tokenizer.json"]["verifiedUsing"][0]["hashValue"] == "ab" * 32
    ends = [sorted(r["to"]) for r in _of_type(graph, "Relationship")]
    assert ends == [sorted(ids.values())] * 2


def _hyperparameters_all(graph: list[dict[str, Any]]) -> list[tuple[str, str]]:
    return [
        (e["key"], e["value"])
        for package in _of_type(graph, "ai_AIPackage")
        for e in package["ai_hyperparameter"]
    ]


def test_add_tokenizer_files_needs_a_tokenizer_with_files() -> None:
    exporter = Spdx3JsonExporter()
    doc = (_make_ci(), _DOC_NAME, _DOC_UUID)
    for model in (AiModelMetadata(), AiModelMetadata(tokenizer=TokenizerInfo())):
        add_tokenizer_files(model, "urn:pkg", {}, doc, exporter, mint=True)
    assert not list(exporter.object_set.objects)
