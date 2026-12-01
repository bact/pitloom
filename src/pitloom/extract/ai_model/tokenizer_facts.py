# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one mapping of a Hugging Face tokenizer's files (``tokenizer_config.json``
and ``tokenizer.json``), already parsed, onto
:class:`~pitloom.core.tokenizer_metadata.TokenizerInfo`.

Both routes call :func:`tokenizer_info`: the Hub route
(:mod:`pitloom.extract.remote.huggingface`, which fetches
``tokenizer_config.json`` only) and the local folder reader
(:mod:`pitloom.extract._hf_sidecar`, which reads both and hashes the tokenizer
files). Each names its own source in the provenance. The class and the
maximum length come through
:func:`~pitloom.extract.ai_model.hf_config.config_fields`, so the two routes
cannot disagree on them.

A record states what a file stores: a missing key is ``None``; an empty list
or table is ``0``. A value of the wrong type is left out with a ``DEBUG``
line (the file parsed: no read failure). The entries of a list or table are
counted, never kept.

See also: :mod:`pitloom.core.tokenizer_metadata`.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from typing import Any, Final

from pitloom.core.evidence import DECLARED, evidence_segment
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.core.tokenizer_metadata import (
    SPECIAL_ROLES,
    SpecialToken,
    TokenizerFile,
    TokenizerInfo,
)
from pitloom.extract.ai_model.hf_config import (
    TOKENIZER_CLASS_KEY,
    TOKENIZER_CONFIG_FILE,
    TOKENIZER_MAX_LENGTH_KEY,
    config_fields,
)
from pitloom.messages.files import Cap

__all__ = [
    "TOKENIZER_FILE_NAMES",
    "TOKENIZER_JSON",
    "TOKENIZER_JSON_CAP",
    "TOKENIZER_JSON_MAX_BYTES",
    "tokenizer_info",
]

_log = logging.getLogger(__name__)

TOKENIZER_JSON: Final = "tokenizer.json"
#: The most bytes of a local ``tokenizer.json`` parsed: it holds the whole
#: vocabulary and merges, parsed whole at about ten times its size in
#: memory. Real files reach about 33 MB (a 256k-token vocabulary); 64 MiB
#: leaves room for twice that. The file is hashed whatever its size.
TOKENIZER_JSON_MAX_BYTES: Final = 64 * 1024 * 1024
#: :data:`TOKENIZER_JSON_MAX_BYTES` as an ``over-cap`` line names it.
TOKENIZER_JSON_CAP: Final = Cap(TOKENIZER_JSON_MAX_BYTES, "byte", "tokenizer-json")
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
_COUNT: Final = "entry_count"
_COUNT_SPECIAL: Final = "special_entry_count"


def _entry(source: str, file: str, key: str, method: str | None = None) -> str:
    """The provenance of a fact: *file*'s *key* in *source*. A count Pitloom
    made of the entries it read (measured) names its *method* and no
    evidence; a value the file states is ``declared``."""
    entry = provenance_segment(provenance_source(source, file=file), "Field", key)
    if method is not None:
        return provenance_segment(entry, "Method", method)
    return f"{entry} | {evidence_segment(DECLARED)}"


def _table(data: object, what: str) -> Mapping[str, Any]:
    """*data* when it is a JSON object, else an empty one (``DEBUG`` when it
    is something else; ``None``: absent, quietly)."""
    if isinstance(data, Mapping):
        return data
    if data is not None:
        _log.debug("%s is not an object; ignored", what)
    return {}


def _text(value: object) -> str | None:
    """*value* when it is a non-blank string."""
    return value if isinstance(value, str) and value.strip() else None


def _token_text(value: object) -> str | None:
    """A special token's text: a non-blank string, or the non-blank
    ``content`` of an ``AddedToken`` object."""
    if isinstance(value, Mapping):
        value = value.get("content")
    return _text(value)


def _count(value: object) -> int | None:
    """How many entries *value* lists: a list or an object (an empty one is
    ``0``); ``None`` for any other type."""
    if isinstance(value, (list, Mapping)):
        return len(value)
    return None


def _special_count(entries: object) -> int | None:
    """How many of the added tokens in *entries* (a list, or the values of
    an object) state ``"special": true``."""
    if isinstance(entries, Mapping):
        entries = list(entries.values())
    if not isinstance(entries, list):
        return None
    return sum(
        1
        for entry in entries
        if isinstance(entry, Mapping) and entry.get("special") is True
    )


def _from_config(
    config: Mapping[str, Any], source: str
) -> tuple[dict[str, Any], dict[str, str], list[SpecialToken]]:
    """The facts and provenance ``tokenizer_config.json`` states, and its
    special tokens."""
    fields = config_fields(None, None, config)
    facts: dict[str, Any] = {}
    provenance: dict[str, str] = {}
    for key, attribute, name in (
        (TOKENIZER_CLASS_KEY, "tokenizer_class", "class"),
        (TOKENIZER_MAX_LENGTH_KEY, "model_max_length", "model_max_length"),
    ):
        stated = fields.extra_data.get(key)
        if stated is not None:
            facts[attribute] = stated.value
            provenance[name] = _entry(source, stated.file, stated.key)
    decoder = config.get("added_tokens_decoder")
    added = _count(decoder)
    if added is None:
        if decoder is not None:
            _log.debug(
                "%s added_tokens_decoder is not an object", TOKENIZER_CONFIG_FILE
            )
    else:
        facts["added_token_count"] = added
        facts["special_token_count"] = _special_count(decoder)
        for name, method in (
            ("added_token_count", _COUNT),
            ("special_token_count", _COUNT_SPECIAL),
        ):
            provenance[name] = _entry(
                source, TOKENIZER_CONFIG_FILE, "added_tokens_decoder", method
            )
    specials = []
    for role in SPECIAL_ROLES:
        key = f"{role}_token"
        token = _token_text(config.get(key))
        if token is not None:
            specials.append(SpecialToken(role, token=token))
            provenance[key] = _entry(source, TOKENIZER_CONFIG_FILE, key)
        elif config.get(key) is not None:
            _log.debug("%s %s is not a token; ignored", TOKENIZER_CONFIG_FILE, key)
    return facts, provenance, specials


def _from_json(
    data: Mapping[str, Any], source: str
) -> tuple[dict[str, Any], dict[str, str]]:
    """The facts and provenance ``tokenizer.json`` states."""
    model = _table(data.get("model"), f"{TOKENIZER_JSON} model")
    pre = _table(data.get("pre_tokenizer"), f"{TOKENIZER_JSON} pre_tokenizer")
    added = _list(data, "added_tokens")
    # fact -> (value, the key it is read from, the method of a count)
    found: dict[str, tuple[Any, str, str | None]] = {
        "model_type": (_text(model.get("type")), "model.type", None),
        "pre_tokenizer": (_text(pre.get("type")), "pre_tokenizer.type", None),
        "vocab_size": (_count(model.get("vocab")), "model.vocab", _COUNT),
        "merge_count": (_count(_list(model, "merges")), "model.merges", _COUNT),
        "added_token_count": (_count(added), "added_tokens", _COUNT),
        "special_token_count": (_special_count(added), "added_tokens", _COUNT_SPECIAL),
    }
    facts: dict[str, Any] = {}
    provenance: dict[str, str] = {}
    for name, (value, key, method) in found.items():
        if value is not None:
            facts[name] = value
            provenance[name] = _entry(source, TOKENIZER_JSON, key, method)
    return facts, provenance


def _list(data: Mapping[str, Any], key: str) -> list[Any] | None:
    """*data*'s *key* when it is a list, else ``None``."""
    value = data.get(key)
    return value if isinstance(value, list) else None


def tokenizer_info(
    tokenizer_config: object,
    tokenizer_json: object,
    files: Sequence[TokenizerFile],
    source: str,
) -> TokenizerInfo | None:
    """What the parsed ``tokenizer_config.json`` and ``tokenizer.json`` (each
    ``None`` when absent or not read) and the tokenizer *files* found state
    of a tokenizer, as *source* (a provenance ``Source:`` label) names it;
    ``None`` when they state nothing and *files* is empty.

    ``tokenizer.json`` is the tokenizer itself, so its added and special
    token counts win over those of ``tokenizer_config.json``'s
    ``added_tokens_decoder``.
    """
    config = _table(tokenizer_config, TOKENIZER_CONFIG_FILE)
    document = _table(tokenizer_json, TOKENIZER_JSON)
    facts, provenance, specials = _from_config(config, source)
    json_facts, json_provenance = _from_json(document, source)
    facts.update(json_facts)
    provenance.update(json_provenance)
    info = TokenizerInfo(
        special_tokens=tuple(specials),
        files=tuple(sorted(files, key=lambda f: f.name)),
        provenance=provenance,
        **facts,
    )
    return None if info.is_empty() else info
