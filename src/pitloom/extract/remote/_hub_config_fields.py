# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The fields a Hugging Face model's config files state: its type and
architecture from ``config.json``, and its hyperparameters from
``config.json`` and ``generation_config.json``.

See also: :mod:`pitloom.extract.remote.huggingface_field` (the other
field-extraction helpers) and :mod:`pitloom.extract.remote.huggingface`
(the one caller).
"""

from __future__ import annotations

from typing import Any

from pitloom.core.model_keys import HYPERPARAMETER_PREFIX
from pitloom.extract.remote._hub_claims import (
    CONFIG_FILE,
    GENERATION_CONFIG_FILE,
    HubRepo,
    file_claim,
    hub_entry,
)

# config.json keys that map directly to SPDX AI hyperparameters
_HYPER_KEYS: tuple[str, ...] = (
    "vocab_size",
    "hidden_size",
    "num_hidden_layers",
    "num_attention_heads",
    "num_key_value_heads",
    "head_dim",
    "intermediate_size",
    "max_position_embeddings",
    "torch_dtype",
    "rope_theta",
    "sliding_window",
    "seq_length",
)

# generation_config.json keys included as hyperparameters
_GEN_HYPER_KEYS: tuple[str, ...] = (
    "temperature",
    "top_p",
    "top_k",
    "repetition_penalty",
    "max_new_tokens",
)


def parse_config_data(
    hf_data: dict[str, Any],
    provenance: dict[str, str],
    repo: HubRepo,
) -> tuple[str | None, str | None, dict[str, Any]]:
    """Extract model type, architecture, and hyperparameters from the config
    files of *repo*."""
    config: dict[str, Any] | None = hf_data.get("config")
    generation_config: dict[str, Any] | None = hf_data.get("generation_config")

    type_of_model: str | None = None
    architecture: str | None = None
    if config:
        model_type = config.get("model_type")
        if model_type:
            type_of_model = str(model_type)
            provenance["type_of_model"] = hub_entry(
                file_claim("type_of_model", CONFIG_FILE, "#/model_type", repo)
            )
        architectures = config.get("architectures")
        if isinstance(architectures, list) and architectures:
            architecture = str(architectures[0])
            provenance["architecture"] = hub_entry(
                file_claim("architecture", CONFIG_FILE, "#/architectures/0", repo)
            )

    hyperparameters: dict[str, Any] = {}
    # Where each hyperparameter was read: its file and its key there.
    read_at: dict[str, tuple[str, str]] = {}
    if config:
        for key in _HYPER_KEYS:
            val = config.get(key)
            if val is not None:
                hyperparameters[key] = val
                read_at[key] = (CONFIG_FILE, key)
    if generation_config:
        for key in _GEN_HYPER_KEYS:
            val = generation_config.get(key)
            if val is not None:
                hyperparameters[f"generation.{key}"] = val
                read_at[f"generation.{key}"] = (GENERATION_CONFIG_FILE, key)
    # One entry per hyperparameter, in sorted order: the files' own key order
    # must not change the output bytes.
    for name in sorted(read_at):
        file, key = read_at[name]
        field = f"{HYPERPARAMETER_PREFIX}.{name}"
        provenance[field] = hub_entry(file_claim(field, file, f"#/{key}", repo))
    return type_of_model, architecture, hyperparameters
