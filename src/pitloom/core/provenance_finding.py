# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Model Provenance Kit report, as precisely as the report states it.

Cisco's Model Provenance Kit (``provenancekit compare|scan ... --json``)
answers "do model A and model B share weights?". :class:`KitReport` keeps
one report's facts as stated: every candidate it lists (a ``scan``'s
``matches`` are candidates, confirmed or not), every score as the report
spells the number (``"0.8293"``, never re-rounded; ``None`` for ``null`` or
absent), the verification and decision strings even when Pitloom does not
know them, ``config_inconsistent`` and the subject's ``model_info``. Timing
fields (``time_seconds``, ``timing``, ``elapsed_ms``, ``*_seconds``) and the
display colour are left out: they differ on every run.

Only a candidate whose ``verification`` is ``weights_agree`` and whose
decision is ``Confirmed Match`` is a confirmed finding
(:attr:`KitCandidate.confirmed`); an unknown verification or decision
string is kept and is never confirmed.

:attr:`~pitloom.core.ai_metadata.AiModelMetadata.provenance_findings` holds
the :class:`KitFinding` of each report bound to a model
(:func:`attach_finding`, the one writer). Only the assembler decides what
SPDX can say of it.

See also: :mod:`pitloom.enrich.provenance_kit` (the reader and the
enricher) and :mod:`pitloom.assemble.spdx3._ai_provenance_kit` (assembly).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, NamedTuple

from pitloom.core.base_model import BaseModelReference, base_model_key
from pitloom.core.dataset_names import is_hub_repo_id

if TYPE_CHECKING:
    from pitloom.core.ai_metadata import AiModelMetadata

__all__ = [
    "CONFIRMED_DECISION",
    "CONFIRMED_VERIFICATION",
    "KIT_NAME",
    "REPORT_KINDS",
    "SCORE_KEYS",
    "ConfigInconsistency",
    "KitCandidate",
    "KitFinding",
    "KitModel",
    "KitModelInfo",
    "KitLineage",
    "KitReport",
    "attach_finding",
    "candidate_lineage",
    "kit_references",
    "own_hub_id",
    "reference_verdict",
]

#: The tool's name, as the SBOM records it (``Tool.name``).
KIT_NAME: Final = "Model Provenance Kit"
#: The report kinds: the kit's subcommand that wrote the report.
REPORT_KINDS: Final = ("scan", "compare")
#: The verification and decision of a confirmed finding.
CONFIRMED_VERIFICATION: Final = "weights_agree"
CONFIRMED_DECISION: Final = "Confirmed Match"
#: The decision of a candidate the weights rule out.
NOT_MATCHED_DECISION: Final = "Not Matched"

#: The numeric scores and signals of a candidate, in the fixed order every
#: output writes them: a ``scan`` match's ``scores`` and a ``compare``'s
#: ``scores`` and ``signals`` (``voa`` is a ``compare`` signal only).
SCORE_KEYS: Final = (
    "pipeline_score",
    "identity_score",
    "mfi_score",
    "mfi_tier",
    "tokenizer_score",
    "eas",
    "nlf",
    "lep",
    "end",
    "wvc",
    "tfv",
    "voa",
)

#: The separator of a ``family_id``'s namespace and family
#: (``openaicommunity--gpt``).
_FAMILY_SEPARATOR: Final = "--"
_NOT_ALNUM: Final = re.compile(r"[^a-z0-9]")


@dataclass(frozen=True)
class KitModel:
    """The other model of a candidate, as the report names it.

    Attributes:
        model_id: A ``scan`` match's ``model_id`` (a short name of the
            kit's database, ``gpt2``), or a ``compare`` operand as typed (a
            Hub id or a local path).
        asset_id: A ``scan`` match's ``asset_id``.
        family_id: A ``scan`` match's ``family_id``
            (``openaicommunity--gpt``: the namespace, lossily, then the
            family).
        family_name: A ``scan`` match's ``family_name`` (``GPT``).
        param_bucket: A ``scan`` match's ``param_bucket`` (``<=1B``).
    """

    model_id: str
    asset_id: str | None = None
    family_id: str | None = None
    family_name: str | None = None
    param_bucket: str | None = None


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
        other: The model compared with the subject.
        scores: Each key of :data:`SCORE_KEYS` the report holds -> the
            number as the report spells it, ``None`` for ``null``.
        match_type: A ``scan`` match's ``match_type`` (``exact_arch``,
            ``similarity``, ``mfi_only``).
        mfi_match: The metadata-fingerprint match kind (``compare``:
            ``mfi_match``; ``scan``: ``mfi_match_type``).
        verification: ``weights_agree``, ``weights_only``, ``unverified``
            or any other string the report states.
        decision: ``provenance_decision`` as stated.
        label: A ``compare``'s ``interpretation.label`` as stated.
    """

    other: KitModel
    scores: Mapping[str, str | None]
    match_type: str | None = None
    mfi_match: str | None = None
    verification: str | None = None
    decision: str | None = None
    label: str | None = None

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


@dataclass(frozen=True)
# pylint: disable-next=too-many-instance-attributes
class KitModelInfo:
    """A ``scan`` report's ``model_info``: what the kit states of the
    subject. Each field is ``None`` when the report states none."""

    model_type: str | None = None
    architectures: tuple[str, ...] | None = None
    hidden_size: int | None = None
    num_hidden_layers: int | None = None
    num_attention_heads: int | None = None
    num_key_value_heads: int | None = None
    head_dim: int | None = None
    intermediate_size: int | None = None
    vocab_size: int | None = None
    tie_word_embeddings: bool | None = None
    hidden_act: str | None = None
    num_parameters: int | None = None
    arch_hash: str | None = None
    family_hash: str | None = None
    param_bucket: str | None = None
    has_weight_signals: bool | None = None


@dataclass(frozen=True)
class KitReport:
    """One report, as read: a file, or the output of a run of the kit.

    Attributes:
        kind: ``scan`` or ``compare`` (:data:`REPORT_KINDS`).
        name: The report's name as the SBOM's provenance names it (a
            file's base name; never a directory).
        shown: The report as messages name it (a file's path as given).
        sha256: The SHA-256 of the report's bytes, lowercase hex.
        subjects: The models the report names as its subject: a ``scan``'s
            ``model_info.model_path``; a ``compare``'s ``model_a`` and
            ``model_b`` (either side can be the model a report binds to).
        candidates: Every candidate, in report order.
        config_inconsistent: Every ``config_inconsistent`` entry (a
            ``scan``'s from ``model_info``), in report order.
        model_info: A ``scan``'s ``model_info``; ``None`` for ``compare``.
        command: For the output of a run of the kit (``--provenance-scan``):
            the run as stated (``provenancekit compare <folder name>
            <base id>``: the model folder by its name, never a path);
            ``None`` for a report file. *name* is the same.
        tool_version: For a run, the kit's version when it could be read
            from its installation (never by running it); ``None`` otherwise.
    """

    kind: str
    name: str
    shown: str
    sha256: str
    subjects: tuple[str, ...]
    candidates: tuple[KitCandidate, ...]
    config_inconsistent: tuple[ConfigInconsistency, ...] = ()
    model_info: KitModelInfo | None = None
    command: str | None = None
    tool_version: str | None = None


@dataclass(frozen=True)
class KitFinding:
    """A report bound to one model: what it states of that model.

    Attributes:
        report: The report.
        subject: The subject the model was bound by, as the report states
            it (never written to the SBOM: it may be a local path).
        candidates: The candidates of the model: every match of a
            ``scan``; the one result of a ``compare``, its other model the
            operand that is not *subject*.
        provenance: The provenance string of the report
            (``Source: Model Provenance Kit | File: ... | Value: sha256:...``).
    """

    report: KitReport
    subject: str
    candidates: tuple[KitCandidate, ...]
    provenance: str

    @property
    def confirmed(self) -> tuple[KitCandidate, ...]:
        """The confirmed candidates, in report order."""
        return tuple(c for c in self.candidates if c.confirmed)


def attach_finding(model: AiModelMetadata, finding: KitFinding) -> None:
    """Add *finding* to *model*'s findings, kept sorted by the report's
    SHA-256 then subject (the order reports are given in never matters):
    the one writer of
    :attr:`~pitloom.core.ai_metadata.AiModelMetadata.provenance_findings`."""
    findings = [*model.provenance_findings, finding]
    findings.sort(key=lambda f: (f.report.sha256, f.subject))
    model.provenance_findings = findings


def _namespace(text: str) -> str:
    """*text* in lower case with every character but a letter or a digit
    left out: how a ``family_id`` spells a Hub owner
    (``openai-community`` -> ``openaicommunity``)."""
    return _NOT_ALNUM.sub("", text.lower())


def reference_verdict(other: KitModel, declared_id: str) -> str:
    """Whether the kit's *other* model is the model *declared_id* (a Hub
    id, or a name) names: ``same``, ``different`` or ``undecided``.

    A full id (``owner/name``) is compared the Hub's way
    (:func:`~pitloom.core.base_model.base_model_key`). A short kit name
    (``gpt2``) is compared on the last path segment of *declared_id*; when
    that agrees and *declared_id* names an owner, the ``family_id``'s
    namespace must spell that owner (``openaicommunity--gpt`` for
    ``openai-community/gpt2``), else the two cannot be told apart from the
    report alone: ``undecided``, never a guess. A *other* that is no Hub
    id (a local path) is ``undecided`` too.
    """
    stated = other.model_id.strip()
    if "/" in stated and is_hub_repo_id(stated):
        same = base_model_key(stated) == base_model_key(declared_id)
        return "same" if same else "different"
    if not is_hub_repo_id(stated):
        return "undecided"  # a path, or no Hub name at all
    owner, _, name = base_model_key(declared_id).rpartition("/")
    if base_model_key(stated) != name:
        return "different"
    if not owner:
        return "same"
    family = (other.family_id or "").partition(_FAMILY_SEPARATOR)
    if family[1] and _namespace(family[0]) == _namespace(owner):
        return "same"
    return "undecided"


class KitLineage(NamedTuple):
    """What a confirmed candidate says of a model's lineage
    (:func:`candidate_lineage`).

    *kind* is ``corroborates`` (the other model is the declared base model
    *base*), ``shares`` (it is no declared base model; *base* is the one it
    could not be told from, when *undecided*), ``self`` (it is the model
    itself) or ``local`` (a local path names it: nothing the SBOM can name).
    """

    kind: str
    base: BaseModelReference | None = None
    undecided: bool = False


def own_hub_id(model: AiModelMetadata) -> str | None:
    """*model*'s own Hugging Face model id, when it has one."""
    hub_id = model.extra_data.get("hf.model_id")
    return hub_id if isinstance(hub_id, str) else None


def candidate_lineage(
    candidate: KitCandidate,
    base_models: list[BaseModelReference] | None,
    own_id: str | None,
) -> KitLineage:
    """What the confirmed *candidate* says of a model that declares
    *base_models* and whose own Hub id is *own_id*: the first declared base
    model it is (:func:`reference_verdict`), else the model itself, else
    another model, with the first declared base model it cannot be told
    from. Every assembler and the enricher decide through here."""
    stated = candidate.other.model_id.strip()
    if not is_hub_repo_id(stated):
        return KitLineage("local")
    verdicts = [
        (reference, reference_verdict(candidate.other, reference.model_id))
        for reference in base_models or []
    ]
    same = next((ref for ref, verdict in verdicts if verdict == "same"), None)
    if same is not None:
        return KitLineage("corroborates", same)
    if own_id is not None and reference_verdict(candidate.other, own_id) == "same":
        return KitLineage("self")
    undecided = next((ref for ref, verdict in verdicts if verdict == "undecided"), None)
    return KitLineage("shares", undecided, undecided is not None)


def kit_references(model: AiModelMetadata) -> list[BaseModelReference]:
    """A reference for the other model of each confirmed finding of *model*
    that is no declared base model (:func:`candidate_lineage` ``shares``),
    in finding order: the models a stub may stand for, named as the kit
    names them (its provenance, the report's)."""
    found = []
    for finding in model.provenance_findings:
        for candidate in finding.confirmed:
            lineage = candidate_lineage(candidate, model.base_models, own_hub_id(model))
            if lineage.kind == "shares":
                found.append(
                    BaseModelReference(
                        candidate.other.model_id.strip(),
                        provenance={"model_id": finding.provenance},
                    )
                )
    return found
