# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the config files of a Hugging Face model folder state, mapped to
model fields: each value with the file and the JSON Pointer it was read
at, a value of the wrong type left out, an empty value no statement.

See also: tests/extract/ai_model/test_hf_config.py (whether a
``config.json`` is a model's) and
tests/extract/model_sidecars/test_model_sidecar_facts.py (the claims).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.extract.ai_model.hf_config import (
    GENERATION_KEYS,
    HYPERPARAMETER_KEYS,
    Stated,
    config_fields,
)
from pitloom.extract.remote._hub_claims import HubRepo
from pitloom.extract.remote._hub_config_fields import parse_config_data

_FOLDER = Path(__file__).parents[2] / "fixtures" / "aimodels" / "hf-folder"


def _fixture(name: str) -> Any:
    return json.loads((_FOLDER / name).read_bytes())


def test_the_fixture_folder_maps_to_each_field_with_its_place() -> None:
    fields = config_fields(
        _fixture("config.json"),
        _fixture("generation_config.json"),
        _fixture("tokenizer_config.json"),
    )
    assert fields.type_of_model == Stated("gpt2", "config.json", "/model_type")
    assert fields.model_family is fields.type_of_model
    assert fields.architecture == Stated(
        "GPT2LMHeadModel", "config.json", "/architectures/0"
    )
    assert fields.tokenizer_class == Stated(
        "GPT2Tokenizer", "tokenizer_config.json", "/tokenizer_class"
    )
    assert fields.hyperparameters == {
        "vocab_size": Stated(50257, "config.json", "/vocab_size"),
        "torch_dtype": Stated("float32", "config.json", "/torch_dtype"),
        "generation.temperature": Stated(0.8, "generation_config.json", "/temperature"),
        "generation.top_p": Stated(0.95, "generation_config.json", "/top_p"),
        "generation.max_new_tokens": Stated(
            32, "generation_config.json", "/max_new_tokens"
        ),
    }


def test_every_key_of_the_two_tables_is_kept_under_its_name() -> None:
    config = {key: n for n, key in enumerate(HYPERPARAMETER_KEYS)}
    generation = {key: n for n, key in enumerate(GENERATION_KEYS)}
    found = config_fields(config, generation, None).hyperparameters
    assert list(found) == [
        *HYPERPARAMETER_KEYS,
        *(f"generation.{key}" for key in GENERATION_KEYS),
    ]
    # a generation key in config.json, or a config key in the other, is not
    assert not config_fields(generation, config, None).hyperparameters


@pytest.mark.parametrize(
    ("config", "type_of_model", "architecture"),
    [
        ({}, None, None),
        ({"model_type": None, "architectures": None}, None, None),
        ({"model_type": "", "architectures": []}, None, None),
        ({"model_type": " ", "architectures": [""]}, None, None),
        ({"model_type": 3, "architectures": "BertModel"}, None, None),
        ({"model_type": ["bert"], "architectures": {"0": "x"}}, None, None),
        ({"model_type": "bert", "architectures": [None, "B"]}, "bert", None),
        ({"architectures": ["A", 7]}, None, "A"),
        ({"architectures": [7]}, None, None),
        ({"architectures": [["x"]]}, None, None),
    ],
    ids=[
        "absent",
        "null",
        "empty",
        "blank",
        "number-and-string",
        "list-and-object",
        "first-entry-no-string",
        "first-entry-only",
        "first-entry-number",
        "first-entry-list",
    ],
)
def test_a_name_is_a_string_that_says_something(
    config: dict[str, Any], type_of_model: str | None, architecture: str | None
) -> None:
    fields = config_fields(config, None, {"tokenizer_class": config.get("model_type")})
    got = (fields.type_of_model, fields.architecture, fields.tokenizer_class)
    values = tuple(None if s is None else s.value for s in got)
    assert values == (type_of_model, architecture, type_of_model)


def test_only_a_scalar_is_a_hyperparameter(caplog: pytest.LogCaptureFixture) -> None:
    config = {
        "vocab_size": [1],
        "hidden_size": None,
        "torch_dtype": {"a": 1},
        "seq_length": True,
        "head_dim": 0,
        "rope_theta": "",
    }
    with caplog.at_level(logging.DEBUG, logger="pitloom"):
        found = config_fields(config, {"top_k": [], "top_p": 0.0}, None)
    assert {k: s.value for k, s in found.hyperparameters.items()} == {
        "seq_length": True,
        "head_dim": 0,
        "rope_theta": "",
        "generation.top_p": 0.0,
    }
    # a wrong type is said at DEBUG, a null is not said at all
    said = [r.getMessage() for r in caplog.records]
    assert sum("is not a scalar" in line for line in said) == 3
    assert not any("hidden_size" in line for line in said)


@pytest.mark.parametrize("top", [None, [], "text", 3, [{"model_type": "bert"}]])
def test_a_file_whose_top_level_is_no_object_states_nothing(top: object) -> None:
    fields = config_fields(top, top, top)
    assert fields == (None, None, {}, None)


def test_the_hub_and_a_local_folder_keep_the_same_fields() -> None:
    """Two mappings of one pair of files (a Hub repository's and a local
    folder's): on well-typed files both keep the same values, at the same
    places."""
    config = _fixture("config.json")
    generation = _fixture("generation_config.json")
    provenance: dict[str, str] = {}
    hub = parse_config_data(
        {"config": config, "generation_config": generation},
        provenance,
        HubRepo("https://huggingface.co/org/model"),
    )
    local = config_fields(config, generation, None)
    assert local.type_of_model and local.architecture
    assert hub == (
        local.type_of_model.value,
        local.architecture.value,
        {k: s.value for k, s in local.hyperparameters.items()},
    )
    places = {
        "type_of_model": local.type_of_model,
        "architecture": local.architecture,
        **{f"hyperparameter.{k}": s for k, s in local.hyperparameters.items()},
    }
    assert set(provenance) == set(places)
    for field, stated in places.items():
        assert f"Source: {stated.file} |" in provenance[field]
        assert f"Location: #{stated.pointer} |" in provenance[field]
