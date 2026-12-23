# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The fields a Hugging Face model's config files state: its type and
architecture from ``config.json``, its hyperparameters from ``config.json``
and ``generation_config.json``, and its tokenizer's class and maximum length
from ``tokenizer_config.json``.

What counts as a stated value is the one rule of
:func:`pitloom.extract.ai_model.hf_config.config_fields`, which the reader
of the files beside a local model uses too.

See also: :mod:`pitloom.extract.remote.huggingface_field` (the other
field-extraction helpers) and :mod:`pitloom.extract.remote.huggingface`
(the callers).
"""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import Any

from pitloom.core.model_keys import HYPERPARAMETER_PREFIX
from pitloom.extract.ai_model.hf_config import Stated, config_fields
from pitloom.extract.remote._hub_claims import HubRepo, file_claim, hub_entry


def parse_config_data(
    hf_data: dict[str, Any],
    provenance: dict[str, str],
    repo: HubRepo,
) -> tuple[str | None, str | None, dict[str, Any]]:
    """Extract model type, architecture, and hyperparameters from the config
    files of *repo*."""
    fields = config_fields(
        hf_data.get("config"), hf_data.get("generation_config"), None
    )

    def value_of(field: str, stated: Stated | None) -> Any:
        """The value of *stated*, its claim recorded; ``None`` for none."""
        if stated is None:
            return None
        claim = file_claim(field, stated.file, f"#{stated.pointer}", repo)
        provenance[field] = hub_entry(claim)
        return stated.value

    type_of_model = value_of("type_of_model", fields.type_of_model)
    architecture = value_of("architecture", fields.architecture)
    # One entry per hyperparameter, in sorted order: the files' own key order
    # must not change the output bytes.
    for name in sorted(fields.hyperparameters):
        value_of(f"{HYPERPARAMETER_PREFIX}.{name}", fields.hyperparameters[name])
    hyperparameters = {k: stated.value for k, stated in fields.hyperparameters.items()}
    return type_of_model, architecture, hyperparameters


def populate_tokenizer_info(
    extra_data: MutableMapping[str, Any], tokenizer_config: object
) -> None:
    """Record in *extra_data* the tokenizer's class and maximum length that
    *tokenizer_config*, the parsed ``tokenizer_config.json`` (``None``: no
    such file), states. Their claims are
    :func:`~pitloom.extract.remote._hub_part_claims.extra_data_claims`'s."""
    fields = config_fields(None, None, tokenizer_config)
    for key, stated in (
        ("hf.tokenizer_class", fields.tokenizer_class),
        ("hf.tokenizer_max_length", fields.tokenizer_max_length),
    ):
        if stated is not None:
            extra_data[key] = stated.value
