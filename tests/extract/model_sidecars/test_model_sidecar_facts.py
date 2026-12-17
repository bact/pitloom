# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the Hugging Face files beside a local model state of it: each fact
with its claim, the model file's own statement first, a file that gave
nothing as a source outcome, and the files as files of the model.

See also: tests/extract/model_sidecars/test_model_sidecars.py (the read of
one file) and test_model_sidecar_surfaces.py (each surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import shutil
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
)
from pitloom.core.model_member import COMPANION_ROLE, DIRECTORY_ROLE
from pitloom.extract import _model_sidecars
from pitloom.extract._model_named import read_model_directory, read_model_file
from pitloom.extract._model_sidecar_facts import fill_from_sidecars
from pitloom.extract._model_sidecars import SidecarCache, sidecar_folder
from pitloom.logging_config import CODE_ATTR
from tests._model_fixtures import (
    HF_FOLDER_SIDECARS,
    copy_directory_fixture,
    fixture_path,
    make_hf_model_folder,
)

pytestmark = pytest.mark.platform

_STATED = "Kind: companion-file | Location: #{} | Container: hf | Asserter: originator"


def _stated(file: str, pointer: str) -> str:
    return f"Source: {file} | {_STATED.format(pointer)} | Basis: declared"


def _fill(folder: Path, meta: AiModelMetadata, **kwargs: Any) -> AiModelMetadata:
    there = sidecar_folder(folder, "m", lambda name: (folder / name).is_file())
    fill_from_sidecars(meta, there, **kwargs)
    return meta


def _outcomes(meta: AiModelMetadata) -> list[tuple[str, str, str, str | None]]:
    return [
        (o.source.label, str(o.source.container), str(o.outcome), o.reason)
        for o in meta.source_outcome
    ]


def test_each_fact_of_the_folder_has_its_claim(tmp_path: Path) -> None:
    folder = make_hf_model_folder(tmp_path / "hf")
    meta = read_model_file(folder / "model.safetensors")
    assert (meta.type_of_model, meta.architecture) == ("gpt2", "GPT2LMHeadModel")
    stated = {k: v for k, v in meta.hyperparameters.items() if k != "parameters"}
    assert stated == {
        "generation.max_new_tokens": 32,
        "generation.temperature": 0.8,
        "generation.top_p": 0.95,
        "torch_dtype": "float32",
        "vocab_size": 50257,
    }
    mine = {
        "model_family": "gpt2",
        "tokenizer_class": "GPT2Tokenizer",
        "tokenizer_vocabulary_size": "14",
    }
    assert {k: meta.properties[k] for k in mine} == mine
    assert {k: meta.raw_metadata[k] for k in mine} == mine
    assert meta.raw_metadata_types == {"tokenizer_vocabulary_size": "integer"}
    claims = {k: v for k, v in meta.provenance.items() if "companion-file" in v}
    assert claims == {
        "type_of_model": _stated("config.json", "/model_type"),
        "architecture": _stated("config.json", "/architectures/0"),
        "property.model_family": _stated("config.json", "/model_type"),
        "property.tokenizer_class": _stated(
            "tokenizer_config.json", "/tokenizer_class"
        ),
        "hyperparameter.generation.max_new_tokens": _stated(
            "generation_config.json", "/max_new_tokens"
        ),
        "hyperparameter.generation.temperature": _stated(
            "generation_config.json", "/temperature"
        ),
        "hyperparameter.generation.top_p": _stated("generation_config.json", "/top_p"),
        "hyperparameter.torch_dtype": _stated("config.json", "/torch_dtype"),
        "hyperparameter.vocab_size": _stated("config.json", "/vocab_size"),
        # a count Pitloom makes of what it read: measured, never declared
        "property.tokenizer_vocabulary_size": (
            "Source: tokenizer.json | Kind: companion-file | "
            "Location: #/model/vocab | Container: hf | Asserter: sbom-tool | "
            "Method: derived | Technique: element-count | Basis: measured"
        ),
    }
    assert not _outcomes(meta)
    assert str(tmp_path) not in json.dumps(meta.provenance)


def test_each_file_read_is_a_file_of_the_model_with_its_hashes(tmp_path: Path) -> None:
    folder = make_hf_model_folder(tmp_path / "hf")
    for name in ("vocab.json", "merges.txt", "unrelated.json"):
        (folder / name).write_bytes(b"{}")
    (folder / "sub").mkdir()
    (folder / "sub" / "special_tokens_map.json").write_bytes(b"{}")
    meta = read_model_file(folder / "model.safetensors")
    listed = sorted([*HF_FOLDER_SIDECARS, "vocab.json", "merges.txt"])
    assert [(f.name, f.role) for f in meta.member_files] == [
        (name, COMPANION_ROLE) for name in listed
    ]
    for file in meta.member_files:
        data = (folder / file.name).read_bytes()
        assert file.sha256 == hashlib.sha256(data).hexdigest()
        assert file.sha512 == hashlib.sha512(data).hexdigest()
    # loom enrich, whose fragment holds no file of the model: facts only
    unlisted = read_model_file(folder / "model.safetensors", group=False)
    assert not unlisted.member_files
    assert unlisted.type_of_model == "gpt2"
    assert unlisted.properties["tokenizer_vocabulary_size"] == "14"


def _meta(**fields: Any) -> AiModelMetadata:
    info = AiModelFormatInfo(model_format=AiModelFormat.SAFETENSORS)
    return AiModelMetadata(name="m", format_info=info, **fields)


@pytest.mark.parametrize(
    ("own", "kept"),
    [(None, "gpt2"), ("", ""), ("bert", "bert")],
    ids=["absent", "empty", "stated"],
)
def test_the_model_file_s_own_statement_stands(
    tmp_path: Path, own: str | None, kept: str
) -> None:
    """Absent is filled; an empty statement is one, and stays, as a real
    one does: no claim is made for a value the folder did not give."""
    folder = make_hf_model_folder(tmp_path / "hf")
    meta = _fill(folder, _meta(type_of_model=own, architecture=own))
    assert meta.type_of_model == kept
    assert meta.architecture == ("GPT2LMHeadModel" if own is None else kept)
    assert ("type_of_model" in meta.provenance) is (own is None)
    assert ("architecture" in meta.provenance) is (own is None)
    # the family is its own field: filled whatever the type
    assert meta.properties["model_family"] == "gpt2"


def test_a_key_the_model_file_states_is_not_replaced(tmp_path: Path) -> None:
    folder = make_hf_model_folder(tmp_path / "hf")
    meta = _fill(
        folder,
        _meta(
            hyperparameters={"vocab_size": 7, "torch_dtype": None},
            properties={"model_family": "own"},
            raw_metadata={"tokenizer_class": "Own"},
        ),
    )
    assert meta.hyperparameters["vocab_size"] == 7
    assert meta.hyperparameters["torch_dtype"] is None  # a key that is there
    assert meta.hyperparameters["generation.top_p"] == 0.95
    assert meta.properties == {
        "model_family": "own",
        "tokenizer_vocabulary_size": "14",
    }
    assert meta.raw_metadata == {
        "tokenizer_class": "Own",
        "tokenizer_vocabulary_size": "14",
    }
    claimed = {k for k, v in meta.provenance.items() if "companion-file" in v}
    assert "property.tokenizer_vocabulary_size" in claimed
    assert not claimed & {
        "hyperparameter.vocab_size",
        "hyperparameter.torch_dtype",
        "property.model_family",
        "property.tokenizer_class",
    }


@pytest.mark.parametrize(
    ("vocabulary", "size"),
    [("{}", "0"), ("[]", "0"), ('[["a", 0.5]]', "1"), ("null", None), ("3", None)],
    ids=["empty-object", "empty-list", "list", "null", "number"],
)
def test_a_vocabulary_is_counted_and_a_missing_one_is_no_claim(
    tmp_path: Path, vocabulary: str, size: str | None
) -> None:
    folder = make_hf_model_folder(tmp_path / "hf")
    text = f'{{"model": {{"vocab": {vocabulary}}}}}'
    (folder / "tokenizer.json").write_text(text, encoding="utf-8")
    meta = _fill(folder, _meta())
    assert meta.properties.get("tokenizer_vocabulary_size") == size
    assert ("property.tokenizer_vocabulary_size" in meta.provenance) is bool(size)
    assert not _outcomes(meta)  # the file parsed: no failure of its source


def test_a_file_that_gives_nothing_is_a_source_outcome_and_the_rest_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    folder = make_hf_model_folder(tmp_path / "hf")
    (folder / "tokenizer.json").write_bytes(b"{")
    (folder / "config.json").write_bytes(b"[]")
    limits = dict(_model_sidecars.LIMITS)
    held = limits["generation_config.json"]
    limits["generation_config.json"] = held._replace(
        size=dataclasses.replace(held.size, limit=8)
    )
    monkeypatch.setattr(_model_sidecars, "LIMITS", limits)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        meta = _fill(folder, _meta())
    assert _outcomes(meta) == [  # in the order of the files' names
        ("config.json", "hf", "failed", "source-malformed"),
        ("generation_config.json", "hf", "refused", "over-reader-model-limit"),
        ("tokenizer.json", "hf", "failed", "source-malformed"),
    ]
    assert [o.note for o in meta.source_outcome] == [
        None,
        "model config, byte limit 8",
        None,
    ]
    assert {o.source.kind for o in meta.source_outcome} == {"companion-file"}
    assert meta.type_of_model is None and not meta.hyperparameters
    assert meta.properties == {"tokenizer_class": "GPT2Tokenizer"}
    # each is still a file of the model
    assert [f.name for f in meta.member_files] == sorted(HF_FOLDER_SIDECARS)
    codes = sorted(getattr(r, CODE_ATTR, "") for r in caplog.records)
    assert codes == ["json-malformed", "json-malformed", "over-cap"]


def test_a_folder_with_none_of_the_files_gives_nothing(tmp_path: Path) -> None:
    folder = tmp_path / "hf"
    folder.mkdir()
    (folder / "other.json").write_bytes(b'{"model_type": "x"}')
    meta = _fill(folder, _meta())
    assert meta == _meta()
    none = _meta()
    fill_from_sidecars(none, None)
    assert none == _meta()


def test_a_gguf_file_takes_nothing_from_its_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its folder's config describes the checkpoint it was converted from:
    no file there is read or listed for it."""
    folder = make_hf_model_folder(tmp_path / "hf")
    shutil.copyfile(fixture_path(AiModelFormat.GGUF), folder / "model.gguf")
    read: list[str] = []
    real = SidecarCache.read

    def spy(self: SidecarCache, *args: Any, **kwargs: Any) -> Any:
        read.append(args[1])
        return real(self, *args, **kwargs)

    monkeypatch.setattr(SidecarCache, "read", spy)
    meta = read_model_file(folder / "model.gguf")
    assert not read and not meta.member_files
    assert not any("companion-file" in v for v in meta.provenance.values())
    assert meta.type_of_model != "gpt2"
    assert read_model_file(folder / "model.safetensors").type_of_model == "gpt2"
    assert read  # not vacuous: the other model of the folder read them


def test_only_the_model_s_own_directory_is_read(tmp_path: Path) -> None:
    """Not its parent's files, nor a subdirectory's: either may hold
    another export."""
    outer = make_hf_model_folder(tmp_path / "hf")
    inner = outer / "onnx"
    inner.mkdir()
    shutil.copyfile(outer / "model.safetensors", inner / "model.safetensors")
    (inner / "sub").mkdir()
    shutil.copyfile(outer / "config.json", inner / "sub" / "config.json")
    meta = read_model_file(inner / "model.safetensors")
    assert meta.type_of_model is None and not meta.member_files
    assert not any("companion-file" in v for v in meta.provenance.values())


def test_a_model_directory_takes_the_files_beside_it_not_those_in_it(
    tmp_path: Path,
) -> None:
    folder = make_hf_model_folder(tmp_path / "hf")
    (folder / "model.safetensors").unlink()
    directory = copy_directory_fixture(AiModelFormat.TF_SAVEDMODEL, folder)
    (directory / "config.json").write_bytes(b'{"model_type": "inside"}')
    meta = read_model_directory(directory)
    assert meta.type_of_model == "gpt2"
    assert meta.provenance["type_of_model"] == _stated("config.json", "/model_type")
    listed = [(f.role, f.name) for f in meta.member_files]
    assert listed == sorted(listed)  # one order, whoever added a file
    roles = {(name, role) for role, name in listed}
    assert ("config.json", COMPANION_ROLE) in roles
    assert (f"{directory.name}/config.json", DIRECTORY_ROLE) in roles
    assert [o.reason for o in meta.source_outcome] == ["no-reader"]


def test_what_a_file_states_is_text_of_another_s_and_is_settled(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A name with a line break and a lone surrogate reaches no log line
    raw, and what is recorded can be written as UTF-8."""
    folder = make_hf_model_folder(tmp_path / "hf")
    hostile = {"model_type": "a\nWARNING: b\ud800", "architectures": ["x\x1b[31m"]}
    (folder / "config.json").write_text(json.dumps(hostile), encoding="ascii")
    with caplog.at_level(logging.INFO, logger="pitloom"):
        meta = read_model_file(folder / "model.safetensors")
    assert meta.type_of_model is not None
    json.dumps(
        [meta.type_of_model, meta.architecture, meta.properties, meta.raw_metadata],
        ensure_ascii=False,
    ).encode("utf-8")
    for record in caplog.records:
        line = record.getMessage()
        assert "\n" not in line and "\x1b" not in line
