# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What one run of Cisco's Model Provenance Kit (``provenancekit scan|compare
--json``) reported, as the enricher reads it.

:class:`KitReport` keeps the candidates a run lists (a ``scan``'s
``matches``, the one result of a ``compare``), each score as the report
spells the number (never re-rounded), the verification and decision
strings as stated, and the ``config_inconsistent`` entries. Only a
candidate whose ``verification`` is ``weights_agree`` and whose decision is
``Confirmed Match``, both exactly, is confirmed
(:attr:`KitCandidate.confirmed`); any other string is kept and never
counts.

:func:`reference_verdict` is the one rule for whether the model the kit
names is the model a card declares.

See also: :mod:`pitloom.enrich.provenance_kit` (the runner, the reader and
the enricher) and :mod:`pitloom.assemble.spdx3._ai_weight_match` (assembly).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from pitloom.core.hub_repo_id import hub_repo_key, is_hub_repo_id

__all__ = [
    "CONFIRMED_DECISION",
    "CONFIRMED_VERIFICATION",
    "EXACT_ARCHITECTURE",
    "KIT_TOOL",
    "NOT_MATCHED_DECISION",
    "SCORE_KEYS",
    "ConfigInconsistency",
    "KitCandidate",
    "KitReport",
    "reference_verdict",
]

#: The kit's PyPI distribution: the name a claim's ``Tool`` states.
KIT_TOOL: Final = "cisco-ai-provenance-kit"

#: The verification of a candidate whose weights were not compared.
UNCOMPARED_VERIFICATION: Final = "unverified"
#: The verification and decision of a confirmed candidate.
CONFIRMED_VERIFICATION: Final = "weights_agree"
CONFIRMED_DECISION: Final = "Confirmed Match"
#: The decision of a candidate the weights rule out.
NOT_MATCHED_DECISION: Final = "Not Matched"
#: The metadata-fingerprint match of a model whose stated configuration is
#: the reference model's.
EXACT_ARCHITECTURE: Final = "exact"

#: The scores of a candidate that are kept, in the order they are written.
SCORE_KEYS: Final = ("pipeline_score", "identity_score", "mfi_score")

#: The separator of a ``family_id``'s namespace and family
#: (``openaicommunity--gpt``).
_FAMILY_SEPARATOR: Final = "--"
_NOT_ALNUM: Final = re.compile(r"[^a-z0-9]")


@dataclass(frozen=True)
class ConfigInconsistency:
    """One ``config_inconsistent`` entry: a config field whose declared
    value the weights contradict.

    Attributes:
        field: The config field (``num_hidden_layers``).
        declared: The declared value as JSON text (``12``); ``None`` for
            ``null``.
        observed: Each observed value as JSON text, in report order.
        model: The model the entry names (a ``compare`` operand as typed),
            when the report names one.
    """

    field: str
    declared: str | None
    observed: tuple[str, ...]
    model: str | None = None


@dataclass(frozen=True)
class KitCandidate:
    """One compared pair: a ``scan`` match or a ``compare`` result.

    Attributes:
        model_id: The other model, as the report names it: a ``scan``
            match's ``model_id`` (a short name of the kit's database,
            ``gpt2``), or the base model a ``compare`` was run against.
        family_id: A ``scan`` match's ``family_id``
            (``openaicommunity--gpt``: the namespace, lossily, then the
            family).
        scores: Each key of :data:`SCORE_KEYS` the report holds -> the
            number as the report spells it, ``None`` for ``null``.
        mfi_match: The metadata-fingerprint match kind (``compare``:
            ``mfi_match``; ``scan``: ``mfi_match_type``).
        verification: ``weights_agree``, ``weights_only``, ``unverified``
            or any other string the report states.
        decision: ``provenance_decision`` as stated.
    """

    model_id: str
    scores: Mapping[str, str | None]
    family_id: str | None = None
    mfi_match: str | None = None
    verification: str | None = None
    decision: str | None = None

    @property
    def confirmed(self) -> bool:
        """Whether the weights confirm the match: ``weights_agree`` and
        ``Confirmed Match``, both exactly; any other value is not."""
        return (
            self.verification == CONFIRMED_VERIFICATION
            and self.decision == CONFIRMED_DECISION
        )

    @property
    def not_matched(self) -> bool:
        """Whether the decision rules the match out (``Not Matched``)."""
        return self.decision == NOT_MATCHED_DECISION

    @property
    def uncompared(self) -> bool:
        """Whether the report says no weights were compared for this pair:
        ``unverified``, with an ``identity_score`` that is ``null``."""
        return (
            self.verification == UNCOMPARED_VERIFICATION
            and self.scores.get("identity_score", "") is None
        )

    @property
    def same_architecture(self) -> bool:
        """Whether the stated configuration is the other model's
        (:data:`EXACT_ARCHITECTURE`)."""
        return self.mfi_match == EXACT_ARCHITECTURE


@dataclass(frozen=True)
class KitReport:
    """One run's report, as read.

    Attributes:
        kind: ``scan`` or ``compare``: the kit's subcommand.
        candidates: Every candidate, in report order.
        config_inconsistent: Every ``config_inconsistent`` entry (a
            ``scan``'s from ``model_info``), in report order.
        weight_signals: A ``scan``'s ``model_info.has_weight_signals``:
            whether the kit computed weight signals for the model
            (``False``: no weights loaded, their extraction failed, or a
            quantisation it skips, so no match rests on the weights);
            ``None`` when the report does not say, and for a ``compare``.
    """

    kind: str
    candidates: tuple[KitCandidate, ...]
    config_inconsistent: tuple[ConfigInconsistency, ...] = ()
    weight_signals: bool | None = None


def _namespace(text: str) -> str:
    """*text* in lower case with every character but a letter or a digit
    left out: how a ``family_id`` spells a Hub owner
    (``openai-community`` -> ``openaicommunity``)."""
    return _NOT_ALNUM.sub("", text.lower())


def reference_verdict(candidate: KitCandidate, declared_id: str) -> str:
    """Whether the model *candidate* names is the model *declared_id* (a
    Hub id) names: ``same``, ``different`` or ``undecided``.

    A full id (``owner/name``) is compared the Hub's way
    (:func:`~pitloom.core.hub_repo_id.hub_repo_key`). A short kit name
    (``gpt2``) is compared on the last path segment of *declared_id*; when
    that agrees and *declared_id* names an owner, the ``family_id``'s
    namespace must spell that owner (``openaicommunity--gpt`` for
    ``openai-community/gpt2``), else the two cannot be told apart from the
    report alone: ``undecided``, never a guess. A name that is no Hub id
    is ``undecided`` too.
    """
    stated = candidate.model_id.strip()
    if not is_hub_repo_id(stated) or not is_hub_repo_id(declared_id):
        return "undecided"
    if "/" in stated:
        same = hub_repo_key(stated) == hub_repo_key(declared_id)
        return "same" if same else "different"
    owner, _, name = hub_repo_key(declared_id).rpartition("/")
    if hub_repo_key(stated) != name:
        return "different"
    if not owner:
        return "same"
    family = (candidate.family_id or "").partition(_FAMILY_SEPARATOR)
    if family[1] and _namespace(family[0]) == _namespace(owner):
        return "same"
    return "undecided"
