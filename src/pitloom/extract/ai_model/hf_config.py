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

from json import loads
from typing import Final

from pitloom.core.internal_error import reraise_internal

__all__ = [
    "CONFIG_FILE",
    "MODEL_CONFIG_MAX_BYTES",
    "MODEL_CONFIG_MAX_CONTAINERS",
    "is_model_config",
]

#: The file a Hugging Face model folder states its model in.
CONFIG_FILE: Final = "config.json"

#: Most bytes of a ``config.json`` read to tell whether it is a model's.
#: The largest met on the Hugging Face Hub are about 1.7 MB: an
#: ImageNet-22k classifier's (``facebook/convnext-large-224-22k``,
#: ``microsoft/beit-base-patch16-224-pt22k-ft22k``), whose ``id2label`` and
#: ``label2id`` hold 21,841 labels each; most hold under 100 kB. 4 MiB is
#: over twice the largest, so no real one reaches it.
MODEL_CONFIG_MAX_BYTES: Final = 4 * 1024 * 1024

#: Most arrays and objects a ``config.json`` may open (its ``[`` and ``{``
#: bytes, counted before any parse; those in a string count too). Real ones
#: open tens. It bounds what the parse builds: a file of the size above made
#: of empty arrays would otherwise take some 30 times its size in memory.
MODEL_CONFIG_MAX_CONTAINERS: Final = 100_000


def _stated(value: object) -> bool:
    """Whether *value* is a string with a visible character: an empty one is
    a placeholder, not a claim."""
    return isinstance(value, str) and bool(value.strip())


def is_model_config(raw: bytes | None) -> bool:
    """Whether *raw*, the bytes of a ``config.json`` read at most
    :data:`MODEL_CONFIG_MAX_BYTES` plus one, is a Hugging Face model's
    config: a JSON object (a UTF-8 BOM allowed) holding a ``model_type``
    that is a string, or an ``architectures`` that is a list holding one,
    not empty (:func:`_stated`). Quiet: a file that is absent (``None``),
    over the limit, of more arrays and objects than
    :data:`MODEL_CONFIG_MAX_CONTAINERS` or that does not parse is no such
    config."""
    if raw is None or len(raw) > MODEL_CONFIG_MAX_BYTES:
        return False
    if raw.count(b"[") + raw.count(b"{") > MODEL_CONFIG_MAX_CONTAINERS:
        return False
    try:
        data = loads(raw)
    except (ValueError, RecursionError) as exc:  # UnicodeDecodeError: ValueError
        reraise_internal(exc)
        return False
    if not isinstance(data, dict):
        return False
    listed = data.get("architectures")
    return _stated(data.get("model_type")) or (
        isinstance(listed, list) and any(_stated(name) for name in listed)
    )
