# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A GGUF file's tokenizer facts, from the header fields
:func:`~pitloom.extract.ai_model.gguf.read_gguf` has already read (the file is
not read again).

The algorithm and pre-tokenizer are the strings of ``tokenizer.ggml.model``
and ``tokenizer.ggml.pre``; the vocabulary size, the merges and the added
tokens are the lengths of their arrays, as the reader recorded them (a
length is only trusted for a key the reader derived from an array); the
special tokens are the ids of ``tokenizer.ggml.{bos,eos,unknown,padding}_token_id``,
as stored (a file may store the sentinel ``4294967295`` for "none"). Each
fact's provenance is the one its ``properties`` entry already has.

See also: :mod:`pitloom.core.tokenizer_metadata`.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any, Final

from pitloom.core.tokenizer_metadata import (
    TOKENIZER_PROVENANCE_PREFIX,
    SpecialToken,
    TokenizerInfo,
)
from pitloom.extract.ai_model._gguf_fields import ARRAY_LENGTH_SUFFIX
from pitloom.extract.ai_model._stated_text import stated_text

__all__ = ["gguf_tokenizer"]

_PREFIX: Final = "tokenizer.ggml."
#: Role -> the GGUF key of its id.
_ID_KEYS: Final = (
    ("bos", "bos_token_id"),
    ("eos", "eos_token_id"),
    ("unk", "unknown_token_id"),
    ("pad", "padding_token_id"),
)


def _whole(value: object) -> int | None:
    """*value* when it is a whole number of zero or more (not a ``bool``)."""
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


def gguf_tokenizer(
    fields: Mapping[str, Any],
    derived: Collection[str],
    provenance: dict[str, str],
) -> TokenizerInfo | None:
    """The tokenizer *fields* (a GGUF header's, with the array lengths
    *derived*) state, or ``None`` when they state none. Each fact's entry
    in *provenance* (the model's) is copied under ``tokenizer.<fact>``."""
    facts: dict[str, Any] = {}
    seen: dict[str, str] = {}  # fact name -> the property it came from

    def take(attribute: str, name: str, key: str, value: object) -> None:
        if value is not None:
            facts[attribute] = value
            seen[name] = f"properties.{key}"

    for attribute, key in (("model_type", "model"), ("pre_tokenizer", "pre")):
        take(
            attribute, attribute, _PREFIX + key, stated_text(fields.get(_PREFIX + key))
        )
    for attribute, key in (
        ("vocab_size", "tokens"),
        ("merge_count", "merges"),
        ("added_token_count", "added_tokens"),
    ):
        length = f"{_PREFIX}{key}{ARRAY_LENGTH_SUFFIX}"
        if length in derived:
            take(attribute, attribute, length, _whole(fields.get(length)))
    specials: list[SpecialToken] = []
    for role, key in _ID_KEYS:
        token_id = _whole(fields.get(_PREFIX + key))
        if token_id is not None:
            specials.append(SpecialToken(role, token_id=token_id))
            seen[f"{role}_token_id"] = f"properties.{_PREFIX}{key}"
    entries = {
        name: provenance[source]
        for name, source in seen.items()
        if source in provenance
    }
    info = TokenizerInfo(special_tokens=tuple(specials), provenance=entries, **facts)
    if info.is_empty():
        return None
    for name, entry in entries.items():
        provenance[f"{TOKENIZER_PROVENANCE_PREFIX}{name}"] = entry
    return info
