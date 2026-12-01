# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model's tokenizer as its sources state it: the precise internal record.

Every fact is optional and ``None`` (or an empty tuple) when no source states
it; ``0`` and ``()`` are real statements ("an empty list of added tokens"),
never the same signal as absent. Nothing here is a format default: a value is
what a file stores. What an SBOM format can say of it is the serialiser's
decision (:mod:`pitloom.assemble.spdx3._ai_tokenizer`).

The per-fact provenance is keyed by the fact's name (:meth:`TokenizerInfo.facts`),
one entry each, in the words of the route that read it. A count Pitloom
computed from the bytes it read has no ``Evidence:`` segment (measured); a
value a file states says ``Evidence: declared``.

See also: :mod:`pitloom.extract.ai_model.tokenizer_facts` (the Hugging Face
mapping), :mod:`pitloom.extract.ai_model._gguf_tokenizer` (GGUF) and
:attr:`pitloom.core.ai_metadata.AiModelMetadata.tokenizer`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata

__all__ = [
    "SPECIAL_ROLES",
    "TOKENIZER_PROVENANCE_PREFIX",
    "SpecialToken",
    "TokenizerFile",
    "TokenizerInfo",
    "attach_tokenizer",
]

#: The special tokens recorded, by role: beginning of sequence, end of
#: sequence, unknown, padding.
SPECIAL_ROLES: Final = ("bos", "eos", "unk", "pad")

#: The key prefix of a tokenizer fact in a model's ``provenance``.
TOKENIZER_PROVENANCE_PREFIX: Final = "tokenizer."

#: Scalar field -> the name of its fact (the provenance key and, in a
#: format that has no richer slot, the key under ``tokenizer.``).
_SCALAR_FACTS: Final = (
    ("tokenizer_class", "class"),
    ("model_type", "model_type"),
    ("pre_tokenizer", "pre_tokenizer"),
    ("model_max_length", "model_max_length"),
    ("vocab_size", "vocab_size"),
    ("added_token_count", "added_token_count"),
    ("special_token_count", "special_token_count"),
    ("merge_count", "merge_count"),
)


@dataclass(frozen=True)
class SpecialToken:
    """A special token of one role as a source states it: its text (a
    Hugging Face ``bos_token``), its id (a GGUF ``bos_token_id``), or both."""

    role: str
    token: str | None = None
    token_id: int | None = None


@dataclass(frozen=True)
class TokenizerFile:
    """A tokenizer file beside a model: its own name (never a path) and its
    measured digests as lowercase hex (``None``: not hashed, the file is
    still there)."""

    name: str
    sha256: str | None = None
    sha512: str | None = None


@dataclass(frozen=True)
class TokenizerInfo:
    """What a model's sources state of its tokenizer.

    Attributes:
        tokenizer_class: ``tokenizer_class`` of ``tokenizer_config.json``.
        model_type: The algorithm: ``tokenizer.json``'s ``model.type`` (``BPE``,
            ``WordPiece``, ``Unigram``) or GGUF's ``tokenizer.ggml.model``.
        pre_tokenizer: GGUF's ``tokenizer.ggml.pre``, or the ``type`` of
            ``tokenizer.json``'s ``pre_tokenizer``.
        model_max_length: ``model_max_length``, below the "unlimited" sentinel,
            as stated: an integer, else the text of a number that is none
            (``"512.9"``), never rounded.
        vocab_size: The entries of ``tokenizer.json``'s ``model.vocab``, or
            GGUF's ``tokenizer.ggml.tokens`` length.
        added_token_count: The entries of the added-tokens list.
        special_token_count: The added tokens marked ``special``.
        merge_count: The entries of ``model.merges`` / ``tokenizer.ggml.merges``.
        special_tokens: The special tokens stated, in :data:`SPECIAL_ROLES` order.
        files: The tokenizer files found beside the model, sorted by name.
        provenance: Fact name -> provenance entry (a mapping nobody mutates).
    """

    tokenizer_class: str | None = None
    model_type: str | None = None
    pre_tokenizer: str | None = None
    model_max_length: int | str | None = None
    vocab_size: int | None = None
    added_token_count: int | None = None
    special_token_count: int | None = None
    merge_count: int | None = None
    special_tokens: tuple[SpecialToken, ...] = ()
    files: tuple[TokenizerFile, ...] = ()
    provenance: Mapping[str, str] = field(default_factory=dict)

    def facts(self) -> list[tuple[str, str | int]]:
        """Each stated fact as ``(name, value)``, sorted by name: the scalar
        fields under their fact names, and each special token's text as
        ``<role>_token`` and its id as ``<role>_token_id``."""
        found: dict[str, str | int] = {}
        for attribute, name in _SCALAR_FACTS:
            value = getattr(self, attribute)
            if value is not None:
                found[name] = value
        for special in self.special_tokens:
            if special.token is not None:
                found[f"{special.role}_token"] = special.token
            if special.token_id is not None:
                found[f"{special.role}_token_id"] = special.token_id
        return sorted(found.items())

    def is_empty(self) -> bool:
        """Whether nothing is stated: no fact and no file."""
        return not self.facts() and not self.files

    def filled_from(self, other: TokenizerInfo | None) -> TokenizerInfo:
        """This record with each fact it lacks taken from *other* (with its
        provenance), and *other*'s files it does not list: what a model
        file states wins over a config file beside it."""
        if other is None:
            return self
        provenance = {**other.provenance, **self.provenance}
        changes: dict[str, Any] = {}
        for attribute, _ in _SCALAR_FACTS:
            if getattr(self, attribute) is None:
                changes[attribute] = getattr(other, attribute)
        roles = {s.role: s for s in other.special_tokens}
        for special in self.special_tokens:
            theirs = roles.get(special.role, SpecialToken(special.role))
            roles[special.role] = SpecialToken(
                special.role,
                special.token if special.token is not None else theirs.token,
                special.token_id if special.token_id is not None else theirs.token_id,
            )
        known = {f.name for f in self.files}
        files = (*self.files, *(f for f in other.files if f.name not in known))
        return replace(
            self,
            **changes,
            special_tokens=tuple(
                roles[role] for role in SPECIAL_ROLES if role in roles
            ),
            files=tuple(sorted(files, key=lambda f: f.name)),
            provenance=provenance,
        )


def attach_tokenizer(meta: AiModelMetadata, info: TokenizerInfo | None) -> None:
    """Record *info* on *meta*, under what *meta* already states (one
    mapping for every route): each fact *meta* lacks, its provenance
    entry under :data:`TOKENIZER_PROVENANCE_PREFIX` in ``meta.provenance``,
    and the files. Nothing for no or an empty *info*."""
    if info is None or info.is_empty():
        return
    merged = info if meta.tokenizer is None else meta.tokenizer.filled_from(info)
    meta.tokenizer = merged
    for name, entry in merged.provenance.items():
        meta.provenance[f"{TOKENIZER_PROVENANCE_PREFIX}{name}"] = entry
