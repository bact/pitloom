# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``config.json`` of a Hugging Face model folder: whether a file of
that name is a model's config (:func:`is_model_config`), the one evidence
that the model files beside it are serialisations of one model.

No fact is taken from the file here: the question is only whether it
describes a model.

See also: :mod:`pitloom.extract._model_evidence` (the bounded read) and
:mod:`pitloom.extract._model_grouping` (the rule that asks).
"""

from __future__ import annotations

import json
from typing import Final

from pitloom.core.internal_error import reraise_internal

__all__ = ["CONFIG_FILE", "MODEL_CONFIG_MAX_BYTES", "is_model_config"]

#: The file a Hugging Face model folder states its model in.
CONFIG_FILE: Final = "config.json"

#: Most bytes of a ``config.json`` read: real ones hold a few kilobytes.
MODEL_CONFIG_MAX_BYTES: Final = 16 * 1024 * 1024


def is_model_config(raw: bytes | None) -> bool:
    """Whether *raw*, the bytes of a ``config.json`` read at most
    :data:`MODEL_CONFIG_MAX_BYTES` plus one, is a Hugging Face model's
    config: a JSON object (a UTF-8 BOM allowed) holding a string
    ``model_type`` or a list ``architectures``. Quiet: a file that is
    absent (``None``), over the limit or does not parse is no such
    config."""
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
