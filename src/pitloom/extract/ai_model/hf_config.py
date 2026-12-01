# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one mapping of a Hugging Face model's config files (``config.json``,
``generation_config.json``, ``tokenizer_config.json``), already parsed, onto
fields of :class:`~pitloom.core.ai_metadata.AiModelMetadata`.

Both routes that read these files call :func:`config_fields`: the Hub route
(:mod:`pitloom.extract.remote.huggingface_field`) for a repository's files,
and :mod:`pitloom.extract._hf_sidecar` for the files beside a local
model file. Each route writes the provenance in its own words from the file
and key every value carries (:class:`Stated`).

Every value is type-checked: a key whose value is of the wrong type is left
out, with a ``DEBUG`` line (no warning: the file parsed, so it is no read
failure). Only scalars become hyperparameters.

See also: :mod:`pitloom.extract._hf_sidecar` (the local reader) and
:mod:`pitloom.extract.remote.huggingface_field` (the Hub route).
"""

from __future__ import annotations

import json
import logging
import math
from collections.abc import Mapping
from typing import Any, Final, NamedTuple

from pitloom.core.internal_error import reraise_internal
from pitloom.messages.files import Cap

__all__ = [
    "CONFIG_FILE",
    "CONFIG_FILES",
    "GENERATION_CONFIG_FILE",
    "MODEL_CONFIG_CAP",
    "MODEL_CONFIG_MAX_BYTES",
    "TOKENIZER_CLASS_KEY",
    "TOKENIZER_CONFIG_FILE",
    "TOKENIZER_MAX_LENGTH_KEY",
    "ConfigFields",
    "Stated",
    "config_fields",
    "is_model_config",
]

_log = logging.getLogger(__name__)

CONFIG_FILE: Final = "config.json"
GENERATION_CONFIG_FILE: Final = "generation_config.json"
TOKENIZER_CONFIG_FILE: Final = "tokenizer_config.json"
#: The config files :func:`config_fields` maps, in the order it reads them.
CONFIG_FILES: Final = (CONFIG_FILE, GENERATION_CONFIG_FILE, TOKENIZER_CONFIG_FILE)

#: The most bytes of one config file read, local or downloaded: each is
#: parsed whole, which takes about ten times its size in memory. These are a
#: few KiB; a ``tokenizer_config.json`` listing thousands of added tokens,
#: about a MiB. 16 MiB leaves room for an order of magnitude more.
MODEL_CONFIG_MAX_BYTES: Final = 16 * 1024 * 1024
#: :data:`MODEL_CONFIG_MAX_BYTES` as an ``over-cap`` line names it for a
#: local model folder's file (the Hub's copy is the ``Hub-JSON`` cap).
MODEL_CONFIG_CAP: Final = Cap(MODEL_CONFIG_MAX_BYTES, "byte", "model-config")


def is_model_config(raw: bytes | None) -> bool:
    """Whether *raw*, the bytes of a ``config.json`` read at most
    :data:`MODEL_CONFIG_MAX_BYTES` plus one, is a Hugging Face model's
    config: a JSON object (a UTF-8 BOM allowed) holding a string
    ``model_type`` or a list ``architectures``. Quiet: a file that is
    absent (``None``), over the cap or does not parse is no such config (its
    sidecar read says what is wrong with it)."""
    if raw is None or len(raw) > MODEL_CONFIG_MAX_BYTES:
        return False
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as exc:  # UnicodeDecodeError: ValueError
        reraise_internal(exc)
        return False
    return isinstance(data, dict) and (
        isinstance(data.get("model_type"), str)
        or isinstance(data.get("architectures"), list)
    )


#: ``config.json`` keys that map directly to SPDX AI hyperparameters.
_HYPER_KEYS: Final = (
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

#: ``generation_config.json`` keys kept as hyperparameters, each under
#: :data:`_GENERATION_PREFIX`.
_GEN_HYPER_KEYS: Final = (
    "temperature",
    "top_p",
    "top_k",
    "repetition_penalty",
    "max_new_tokens",
)
_GENERATION_PREFIX: Final = "generation."

#: Sentinel some tokenizers use for "unlimited" context length; this or more
#: states no length.
_TOKENIZER_MAX_LEN_UNLIMITED: Final = 10**20

#: The ``extra_data`` keys the tokenizer config fills.
TOKENIZER_CLASS_KEY: Final = "hf.tokenizer_class"
TOKENIZER_MAX_LENGTH_KEY: Final = "hf.tokenizer_max_length"


class Stated(NamedTuple):
    """A value as a config file states it."""

    value: Any
    file: str  # the config file's name (CONFIG_FILE, ...)
    key: str  # the key in that file


class ConfigFields(NamedTuple):
    """What the config files state, mapped to model fields; a field the
    files do not state is ``None`` or left out of its map."""

    type_of_model: Stated | None
    architecture: Stated | None
    #: Hyperparameter name -> value: the ``config.json`` keys in
    #: :data:`_HYPER_KEYS` order, then the ``generation.*`` ones.
    hyperparameters: dict[str, Stated]
    #: ``extra_data`` key -> value: the tokenizer class, then its length.
    extra_data: dict[str, Stated]

    @property
    def model_family(self) -> Stated | None:
        """The model family: ``model_type``, the one statement
        :attr:`type_of_model` holds too, so the two never disagree."""
        return self.type_of_model


def _ignored(file: str, key: str, kind: str) -> None:
    """The ``DEBUG`` line for a key left out because it is not *kind*."""
    _log.debug("%s %s is not %s; ignored", file, key, kind)


def _text(data: Mapping[str, Any], file: str, key: str) -> Stated | None:
    """*data*'s *key* when it is a non-blank string."""
    value = data.get(key)
    if value is None:
        return None
    if isinstance(value, str) and value.strip():
        return Stated(value, file, key)
    _ignored(file, key, "a non-blank string")
    return None


def _first_architecture(config: Mapping[str, Any]) -> Stated | None:
    """The first of ``config.json``'s ``architectures``, a non-blank string."""
    value = config.get("architectures")
    if value is None:
        return None
    if isinstance(value, list) and value and isinstance(value[0], str):
        if value[0].strip():
            return Stated(value[0], CONFIG_FILE, "architectures")
    elif isinstance(value, list) and not value:
        return None  # stated as none
    _ignored(CONFIG_FILE, "architectures", "a list of non-blank strings")
    return None


def _scalars(
    data: Mapping[str, Any], file: str, keys: tuple[str, ...], prefix: str = ""
) -> dict[str, Stated]:
    """Each of *keys* that *data* states as a scalar (a string, a number or a
    boolean), named *prefix* and the key; ``null`` states none."""
    found: dict[str, Stated] = {}
    for key in keys:
        value = data.get(key)
        if value is None:
            continue
        if isinstance(value, (str, int, float)):  # bool is an int
            found[f"{prefix}{key}"] = Stated(value, file, key)
        else:
            _ignored(file, key, "a scalar")
    return found


def _length_as_stated(value: object) -> int | str | None:
    """A tokenizer's ``model_max_length`` as the file states it: an integer
    (or an integral float, ``512.0``) as that ``int``; a number that is not
    one (``512.9``, ``NaN``) as its text, never coarsened; ``None`` for no
    length: negative, ``Infinity`` or from :data:`_TOKENIZER_MAX_LEN_UNLIMITED`
    up (the "unlimited" sentinel), or not a number (a boolean is none).
    Every route reads it here, through :func:`config_fields`."""
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None
    if math.isnan(value):
        return "NaN"  # as JSON writes it
    if not 0 <= value < _TOKENIZER_MAX_LEN_UNLIMITED:
        return None  # "unlimited", or no length
    if isinstance(value, int) or value.is_integer():
        return int(value)
    return repr(value)


def _tokenizer_length(tokenizer_config: Mapping[str, Any]) -> Stated | None:
    """``model_max_length`` as :func:`_length_as_stated` reads it."""
    key = "model_max_length"
    value = tokenizer_config.get(key)
    if value is None:
        return None
    length = _length_as_stated(value)
    if length is None and (
        not isinstance(value, (int, float)) or isinstance(value, bool)
    ):
        _ignored(TOKENIZER_CONFIG_FILE, key, "a number")
    return None if length is None else Stated(length, TOKENIZER_CONFIG_FILE, key)


def _mapping(data: object, file: str) -> Mapping[str, Any]:
    """*data* when it is a JSON object, else an empty one (``None``: the
    file is absent, quietly)."""
    if data is None or isinstance(data, Mapping):
        return data or {}
    _ignored(file, "(top level)", "an object")
    return {}


def config_fields(
    config: object, generation_config: object, tokenizer_config: object
) -> ConfigFields:
    """Map the parsed ``config.json``, ``generation_config.json`` and
    ``tokenizer_config.json`` (each ``None`` when absent) onto model fields:

    - ``model_type`` -> ``type_of_model`` and ``model_family``; the first
      ``architectures`` entry -> ``architecture``;
    - the ``config.json`` keys of :data:`_HYPER_KEYS` and the
      ``generation_config.json`` keys of :data:`_GEN_HYPER_KEYS` (prefixed
      ``generation.``) -> ``hyperparameters``;
    - ``tokenizer_class`` -> ``extra_data["hf.tokenizer_class"]``;
      ``model_max_length`` below the "unlimited" sentinel, as stated (an
      ``int``, else the text of a number that is no integer) ->
      ``extra_data["hf.tokenizer_max_length"]``.

    A value of the wrong type is left out (``DEBUG``); so is a file whose
    top level is no object.
    """
    model = _mapping(config, CONFIG_FILE)
    generation = _mapping(generation_config, GENERATION_CONFIG_FILE)
    tokenizer = _mapping(tokenizer_config, TOKENIZER_CONFIG_FILE)
    hyperparameters = _scalars(model, CONFIG_FILE, _HYPER_KEYS)
    hyperparameters.update(
        _scalars(
            generation, GENERATION_CONFIG_FILE, _GEN_HYPER_KEYS, _GENERATION_PREFIX
        )
    )
    extra_data: dict[str, Stated] = {}
    tokenizer_class = _text(tokenizer, TOKENIZER_CONFIG_FILE, "tokenizer_class")
    if tokenizer_class is not None:
        extra_data[TOKENIZER_CLASS_KEY] = tokenizer_class
    length = _tokenizer_length(tokenizer)
    if length is not None:
        extra_data[TOKENIZER_MAX_LENGTH_KEY] = length
    return ConfigFields(
        type_of_model=_text(model, CONFIG_FILE, "model_type"),
        architecture=_first_architecture(model),
        hyperparameters=hyperparameters,
        extra_data=extra_data,
    )
