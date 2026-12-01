# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The tokenizer record (:class:`~pitloom.core.tokenizer_metadata.TokenizerInfo`)
every route that can know it fills: a local folder's ``tokenizer_config.json``
and ``tokenizer.json`` with the digests of the tokenizer files, the Hub's
``tokenizer_config.json`` through the same mapping, and a GGUF header.

See also: tests/assemble/test_ai_tokenizer.py (the SBOM),
tests/extract/test_hf_sidecar.py (the config files beside a model).
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import shutil
from pathlib import Path
from typing import Any

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.provenance import parse_provenance_value
from pitloom.core.tokenizer_metadata import SpecialToken, TokenizerFile, TokenizerInfo
from pitloom.extract import _hf_sidecar
from pitloom.extract.ai_model.hf_config import MODEL_CONFIG_CAP
from pitloom.extract.ai_model.tokenizer_facts import TOKENIZER_JSON_CAP, tokenizer_info
from pitloom.extract.model_target import read_model_file
from pitloom.logging_config import CODE_ATTR
from pitloom.messages.files import Cap
from tests._model_fixtures import make_hf_folder

pytestmark = pytest.mark.platform

_GGUF = Path(__file__).resolve().parents[1] / "fixtures" / "aimodels" / "gguf"
_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "aimodels" / "hf-folder"


def _read(folder: Path, name: str = "model.safetensors") -> AiModelMetadata:
    return read_model_file(folder / name, shown=f"hf/{name}")


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [getattr(r, CODE_ATTR) for r in caplog.records if hasattr(r, CODE_ATTR)]


def _info(config: Any = None, document: Any = None) -> TokenizerInfo | None:
    return tokenizer_info(config, document, (), "Hugging Face model folder")


def test_a_folder_gives_the_facts_the_files_state(tmp_path: Path) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    meta = _read(folder)
    info = meta.tokenizer
    assert info is not None
    assert dataclasses.replace(info, files=(), provenance={}) == TokenizerInfo(
        tokenizer_class="GPT2Tokenizer",
        model_type="BPE",
        pre_tokenizer="ByteLevel",
        model_max_length=1024,
        vocab_size=14,
        added_token_count=2,
        special_token_count=1,
        merge_count=4,
        special_tokens=tuple(
            SpecialToken(role, token="<|endoftext|>") for role in ("bos", "eos", "unk")
        ),
    )
    # The digests are those of the bytes (no text-mode newline change).
    assert [f.name for f in info.files] == ["tokenizer.json", "tokenizer_config.json"]
    for tokenizer_file in info.files:
        data = (folder / tokenizer_file.name).read_bytes()
        assert tokenizer_file.sha256 == hashlib.sha256(data).hexdigest()
        assert tokenizer_file.sha512 == hashlib.sha512(data).hexdigest()
    provenance = info.provenance
    folder_src = "Source: Hugging Face model folder"
    assert {
        name: provenance[name]
        for name in (
            "class",
            "vocab_size",
            "special_token_count",
            "model_max_length",
            "bos_token",
            "model_type",
        )
    } == {
        "class": f"{folder_src} | File: tokenizer_config.json"
        " | Field: tokenizer_class | Evidence: declared",
        "vocab_size": f"{folder_src} | File: tokenizer.json"
        " | Field: model.vocab | Method: entry_count",
        "special_token_count": f"{folder_src} | File: tokenizer.json"
        " | Field: added_tokens | Method: special_entry_count",
        "model_max_length": f"{folder_src} | File: tokenizer_config.json"
        " | Field: model_max_length | Evidence: declared",
        "bos_token": f"{folder_src} | File: tokenizer_config.json"
        " | Field: bos_token | Evidence: declared",
        "model_type": f"{folder_src} | File: tokenizer.json"
        " | Field: model.type | Evidence: declared",
    }
    assert meta.provenance["tokenizer.vocab_size"] == provenance["vocab_size"]
    assert not [v for v in meta.provenance.values() if str(tmp_path) in v]


def test_no_tokenizer_file_gives_none_and_says_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    for name in ("tokenizer.json", "tokenizer_config.json"):
        (folder / name).unlink()
    (folder / "vocab.json").mkdir()  # a directory is no file
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        meta = _read(folder)
    assert meta.tokenizer is None
    assert not [k for k in meta.provenance if k.startswith("tokenizer.")]
    assert [r for r in caplog.records if r.levelno >= logging.WARNING] == []


@pytest.mark.parametrize(
    ("config", "document", "expected"),
    [
        pytest.param(None, None, None, id="absent"),
        pytest.param({}, {}, None, id="empty-objects"),
        pytest.param(
            None,
            {"model": {"type": "BPE", "vocab": {}, "merges": []}, "added_tokens": []},
            [("added_token_count", 0), ("merge_count", 0), ("model_type", "BPE")]
            + [("special_token_count", 0), ("vocab_size", 0)],
            id="empty-but-present-is-zero",
        ),
        pytest.param(
            None,
            {"model": {"type": "WordPiece"}},
            [("model_type", "WordPiece")],
            id="absent-key-is-none",
        ),
        pytest.param(
            None,
            {"model": {"type": "Unigram", "vocab": [["a", -1.0], ["b", -2.0]]}},
            [("model_type", "Unigram"), ("vocab_size", 2)],
            id="unigram-vocab-is-a-list",
        ),
        pytest.param(
            None,
            {
                "model": {"type": 5, "vocab": "x", "merges": {}},
                "added_tokens": "x",
                "pre_tokenizer": [],
            },
            None,
            id="wrong-types-dropped",
        ),
        pytest.param(
            {"tokenizer_class": "", "model_max_length": 1e30, "bos_token": 5},
            None,
            None,
            id="config-blank-unlimited-and-wrong-type",
        ),
        pytest.param(
            {"bos_token": {"content": "<s>"}, "model_max_length": True},
            None,
            [("bos_token", "<s>")],
            id="added-token-object-and-boolean-length",
        ),
        pytest.param(
            {"model_max_length": 512.9},
            None,
            [("model_max_length", "512.9")],
            id="fractional-length-as-stated",
        ),
        pytest.param(
            {"model_max_length": 512.0},
            None,
            [("model_max_length", 512)],
            id="integral-float-length-is-an-int",
        ),
        pytest.param(
            {"model_max_length": float("nan")},
            None,
            [("model_max_length", "NaN")],
            id="nan-length-as-stated",
        ),
        pytest.param(
            {"model_max_length": float("inf")}, None, None, id="infinite-is-unlimited"
        ),
        pytest.param(
            {"added_tokens_decoder": {}},
            None,
            [("added_token_count", 0), ("special_token_count", 0)],
            id="empty-decoder-is-zero",
        ),
        pytest.param(
            {"added_tokens_decoder": {"1": {"special": True}, "2": {"special": 1}}},
            {
                "added_tokens": [
                    {"special": False},
                    {"special": True},
                    {"special": True},
                ]
            },
            [("added_token_count", 3), ("special_token_count", 2)],
            id="tokenizer-json-wins-over-the-decoder",
        ),
        pytest.param(
            {"added_tokens_decoder": {"1": {"special": True}, "2": {"special": 1}}},
            None,
            [("added_token_count", 2), ("special_token_count", 1)],
            id="decoder-counts-only-true",
        ),
    ],
)
def test_the_mapping_keeps_the_three_states_apart(
    config: Any, document: Any, expected: list[tuple[str, Any]] | None
) -> None:
    info = _info(config, document)
    assert (None if info is None else info.facts()) == (
        None if expected is None else sorted(expected)
    )


def test_a_statement_is_never_a_default() -> None:
    """Only ``model.vocab`` is counted for the vocabulary: ``config.json``'s
    ``vocab_size`` is a hyperparameter, not a tokenizer fact."""
    info = _info({"tokenizer_class": "T"}, {"model": {"type": "BPE"}})
    assert info is not None
    assert (info.vocab_size, info.merge_count, info.pre_tokenizer) == (None, None, None)


def test_the_hub_and_the_folder_map_one_config_alike(tmp_path: Path) -> None:
    """Drift guard: one ``tokenizer_config.json`` dict, two routes, one set of
    facts; only the provenance ``Source:`` differs."""
    pytest.importorskip("huggingface_hub")
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.remote import read_huggingface

    # pylint: disable-next=import-outside-toplevel
    from tests.extract.remote.hf_patches._hf_patches_base import _patch_hf_calls

    config = json.loads((_FIXTURE / "tokenizer_config.json").read_bytes())
    folder = make_hf_folder(tmp_path / "hf")
    (folder / "tokenizer.json").unlink()
    with _patch_hf_calls(config=None, tokenizer_config=config):
        hub = read_huggingface("owner/model")
    local = _read(folder)
    assert hub.tokenizer is not None and local.tokenizer is not None
    assert hub.tokenizer.facts() == local.tokenizer.facts()
    assert hub.tokenizer.facts()  # not vacuous
    assert hub.tokenizer.files == ()  # the Hub route fetches no tokenizer file
    hub_src = "Source: Hugging Face Hub | File: tokenizer_config.json"
    assert hub.tokenizer.provenance["class"] == (
        f"{hub_src} | Field: tokenizer_class | Evidence: declared"
    )
    assert hub.tokenizer.provenance["special_token_count"] == (
        f"{hub_src} | Field: added_tokens_decoder | Method: special_entry_count"
    )
    for name, entry in hub.tokenizer.provenance.items():
        assert parse_provenance_value(entry)["source"] == "Hugging Face Hub"
        assert (
            parse_provenance_value(local.tokenizer.provenance[name])["source"]
            == "Hugging Face model folder"
        )


@pytest.mark.parametrize(
    ("name", "tokens", "pre", "merges", "ids"),
    [
        ("ggml-vocab-bert-bge", 30522, "bert-bge", None, {"unk": 100, "pad": 0}),
        ("ggml-vocab-phi-3", 32064, "default", None, {"bos": 1, "eos": 32000}),
        ("stories260K", 512, None, None, {"unk": 0, "pad": 4294967295}),
    ],
)
def test_a_gguf_header_gives_its_tokenizer(
    name: str, tokens: int, pre: str | None, merges: int | None, ids: dict[str, int]
) -> None:
    meta = read_model_file(_GGUF / f"{name}.gguf")
    info = meta.tokenizer
    assert info is not None
    assert (info.vocab_size, info.pre_tokenizer, info.merge_count) == (
        tokens,
        pre,
        merges,
    )
    assert info.model_type == meta.properties["tokenizer.ggml.model"]
    assert str(info.vocab_size) == meta.properties["tokenizer.ggml.tokens.length"]
    stated = {s.role: s.token_id for s in info.special_tokens}
    assert {k: v for k, v in stated.items() if k in ids} == ids
    assert all(s.token is None for s in info.special_tokens)  # ids only
    assert info.files == ()
    # The tokenizer's provenance is the property's own, not a second claim.
    assert (
        meta.provenance["tokenizer.vocab_size"]
        == meta.provenance["properties.tokenizer.ggml.tokens.length"]
    )


@pytest.mark.parametrize(
    ("kind", "code", "words"),
    [
        ("not-json", "json-malformed", "not valid JSON for the tokenizer; "),
        (
            "oversize",
            "over-cap",
            "larger than the 24-byte x cap; not parsed; listed with its digest",
        ),
        ("over-model-config-cap", None, None),
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_tokenizer_json_has_its_own_cap_and_wording(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
    code: str | None,
    words: str | None,
) -> None:
    """A bad ``tokenizer.json`` warns once, naming it and what it is read
    for, and keeps the config's facts and its own digest. It is held to its
    own cap, not the config files' (``over-model-config-cap``: parsed, no
    line)."""
    folder = make_hf_folder(tmp_path / "hf")
    shutil.copyfile(folder / "model.safetensors", folder / "other.safetensors")
    for name in ("config.json", "generation_config.json"):
        (folder / name).unlink()
    data = b'{"model": {"type": "BPE"}' + (b"" if kind == "not-json" else b"}")
    (folder / "tokenizer.json").write_bytes(data)
    (folder / "tokenizer_config.json").write_bytes(b'{"tokenizer_class": "T"}')
    small = Cap(24, "byte", "x")  # only tokenizer.json is over it
    assert len(data) > small.limit >= (folder / "tokenizer_config.json").stat().st_size
    cap = "TOKENIZER_JSON_CAP" if kind == "oversize" else "MODEL_CONFIG_CAP"
    monkeypatch.setattr(_hf_sidecar, cap, small)
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        models = [_read(folder), _read(folder, "other.safetensors")]
    assert _codes(caplog) == ([] if code is None else [code])
    if words is not None:
        assert caplog.records[0].getMessage().startswith("FILE=hf/tokenizer.json: ")
        assert words in caplog.records[0].getMessage()
    for meta in models:
        info = meta.tokenizer
        assert info is not None
        assert info.tokenizer_class == "T"  # the config's fact stands
        parsed = kind == "over-model-config-cap"
        assert info.model_type == ("BPE" if parsed else None)
        # No digest is not no file: the bytes are hashed, whatever parsed.
        assert (
            TokenizerFile(
                "tokenizer.json",
                hashlib.sha256(data).hexdigest(),
                hashlib.sha512(data).hexdigest(),
            )
            in info.files
        )


def test_the_tokenizer_json_cap_fits_real_files() -> None:
    """Real ``tokenizer.json`` files reach about 33 MB: above the config
    files' 16 MiB, within the tokenizer's own 64 MiB."""
    assert TOKENIZER_JSON_CAP.limit == 64 * 1024 * 1024
    assert MODEL_CONFIG_CAP.limit < 33_000_000 < TOKENIZER_JSON_CAP.limit
    assert TOKENIZER_JSON_CAP.purpose != MODEL_CONFIG_CAP.purpose


def test_an_lfs_pointer_is_listed_without_a_digest(tmp_path: Path) -> None:
    folder = make_hf_folder(tmp_path / "hf")
    pointer = (
        f"version https://git-lfs.github.com/spec/v1\noid sha256:{'a' * 64}\nsize 9\n"
    )
    (folder / "tokenizer.json").write_bytes(pointer.encode())
    info = _read(folder).tokenizer
    assert info is not None
    assert TokenizerFile("tokenizer.json") in info.files


@pytest.mark.parametrize(
    ("decoder", "said"),
    [
        pytest.param(5, True, id="number"),
        pytest.param("text", True, id="string"),
        pytest.param(False, True, id="false-is-not-absent"),
        pytest.param(None, False, id="null-is-absent"),
    ],
)
def test_an_added_tokens_decoder_of_the_wrong_type_counts_nothing_and_says_so(
    caplog: pytest.LogCaptureFixture, decoder: Any, said: bool
) -> None:
    with caplog.at_level(logging.DEBUG, logger="pitloom.extract.ai_model"):
        info = _info({"tokenizer_class": "T", "added_tokens_decoder": decoder})
    assert info is not None and info.facts() == [("class", "T")]
    lines = [r.getMessage() for r in caplog.records if "decoder" in r.getMessage()]
    assert lines == (
        ["tokenizer_config.json added_tokens_decoder is not an object"] if said else []
    )
