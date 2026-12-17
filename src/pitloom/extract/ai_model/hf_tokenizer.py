# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The tokenizer files of a Hugging Face model folder: their names
(:data:`TOKENIZER_FILE_NAMES`), the limits on the one that is parsed
(``tokenizer.json``) and the one fact counted from it, the size of its
vocabulary (:func:`vocabulary_size`).

A record states what the file stores: a missing table is ``None``, an empty
one ``0``. The entries are counted, never kept.

See also: :mod:`pitloom.extract.ai_model.hf_config` (the tokenizer's class,
from ``tokenizer_config.json``) and :mod:`pitloom.extract._model_sidecars`
(the reader).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from pitloom.extract.ai_model.hf_config import TOKENIZER_CONFIG_FILE
from pitloom.messages.files import Cap

__all__ = [
    "TOKENIZER_FILE_NAMES",
    "TOKENIZER_JSON",
    "TOKENIZER_JSON_CAP",
    "TOKENIZER_JSON_CONTAINERS_CAP",
    "TOKENIZER_JSON_MAX_BYTES",
    "TOKENIZER_JSON_MAX_CONTAINERS",
    "VOCABULARY_POINTER",
    "vocabulary_size",
]

#: The tokenizer itself, as the ``tokenizers`` library writes it.
TOKENIZER_JSON: Final = "tokenizer.json"
#: Most bytes of a ``tokenizer.json`` parsed: it holds the whole vocabulary
#: and its merges. Real files reach about 33 MB (a vocabulary of 256,000
#: entries); 64 MiB leaves room for twice that. The file is hashed whatever
#: its size. The parse costs memory by the entry, not by the byte, and the
#: document is dropped once its count is taken. Process peak measured
#: (CPython 3.13, Linux): 236 MiB for a file of real shape (18 MB: 256,000
#: entries, 500,000 merges); 861 MiB for one at both limits (4,000,000
#: arrays of two short strings, the rest vocabulary); 1,031 MiB for 64 MiB
#: of the shortest distinct entries (6.2 million).
TOKENIZER_JSON_MAX_BYTES: Final = 64 * 1024 * 1024
#: Most arrays and objects a ``tokenizer.json`` may open (counted as
#: :func:`~pitloom.extract.ai_model.hf_config.over_containers` counts them).
#: A real one opens one per merge written as a pair and one per entry of a
#: Unigram vocabulary: some 600,000 at most. It keeps a file of empty
#: arrays (22 million in 64 MiB: 1.5 GiB in the parse) under the peak of a
#: file of entries, above.
TOKENIZER_JSON_MAX_CONTAINERS: Final = 4_000_000
#: The two limits as an ``over-cap`` line names them.
TOKENIZER_JSON_CAP: Final = Cap(TOKENIZER_JSON_MAX_BYTES, "byte", "tokenizer-json")
TOKENIZER_JSON_CONTAINERS_CAP: Final = Cap(
    TOKENIZER_JSON_MAX_CONTAINERS, "item", "tokenizer-json-array-or-object"
)
#: The tokenizer files looked for beside a local model, by name (sorted).
TOKENIZER_FILE_NAMES: Final = (
    "added_tokens.json",
    "merges.txt",
    "special_tokens_map.json",
    "spiece.model",
    TOKENIZER_JSON,
    TOKENIZER_CONFIG_FILE,
    "vocab.json",
)
#: Where ``tokenizer.json`` holds its vocabulary, a JSON Pointer.
VOCABULARY_POINTER: Final = "/model/vocab"


def vocabulary_size(tokenizer_json: object) -> int | None:
    """How many entries the vocabulary of the parsed ``tokenizer.json``
    *tokenizer_json* holds: those of its ``model.vocab``, an object (BPE,
    WordPiece: token to id) or a list (Unigram: token and score); an empty
    one is ``0``. ``None`` when the file states none: no object at its top
    level or under ``model``, no ``vocab``, or one of another type."""
    if not isinstance(tokenizer_json, Mapping):
        return None
    model = tokenizer_json.get("model")
    if not isinstance(model, Mapping):
        return None
    vocabulary = model.get("vocab")
    if isinstance(vocabulary, (list, Mapping)):
        return len(vocabulary)
    return None
