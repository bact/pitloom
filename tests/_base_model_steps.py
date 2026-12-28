# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Models whose sources differ on a base model, met one after another as a
run meets them, for the tests of the records made of them.

See also: tests/core/test_base_model_conflict.py (each record) and
tests/core/test_base_model_conflict_links.py (against the links).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_caller import mark_read, with_caller_bases
from pitloom.core.base_model_card import CardRelation
from pitloom.core.base_model_conflict import base_model_conflicts
from pitloom.core.base_model_key import own_name_key
from pitloom.core.claim.entry import entry_claims
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.enrich.provenance_kit import _enricher
from pitloom.enrich.readme import ReadmeEnricher
from pitloom.extract.remote._hub_base_models import (
    RelationTag,
    card_relation_statements,
    tag_statements,
)
from pitloom.extract.remote._hub_claims import HubRepo

__all__ = [
    "Row",
    "records_of",
    "Step",
    "Steps",
    "claims_in",
    "conflicts_of",
    "met",
    "read_model",
]

#: A candidate: its status, value, source and those that agree with it.
Row = tuple[str, str, str, list[str]]
#: One source met: what it does to the model, given a folder to write in.
Step = Callable[[AiModelMetadata, Path], None]


def _claim(label: str, location: str | None) -> cm.Claim:
    source = cm.SourceRef(label=label, kind=cm.KIND_ARTIFACT_CONTENT, location=location)
    return cm.Claim(
        field="base_model", source=source, asserter=cm.ORIGINATOR, basis=cm.DECLARED
    )


def read_model(*bases: str) -> AiModelMetadata:
    """The model ``org/me``, whose file states *bases* (none: that there is
    none)."""
    model = AiModelMetadata(name="org/me", base_models=list(bases))
    keys = [f"general.base_model.{at}.repo_url" for at in range(len(bases))]
    claims = [_claim("m.gguf", key) for key in keys or ["general.base_model.count"]]
    model.provenance["base_model"] = claims_entry(*claims)
    mark_read(model)
    return model


class Steps:
    """The steps, each a source."""

    @staticmethod
    def caller(bases: list[str] | None, words: str | None = None) -> Step:
        """A library caller sets *bases*, with a claim of each that has its
        own *words* as the ``Note``."""

        def step(model: AiModelMetadata, _: Path) -> None:
            model.base_models = None if bases is None else list(bases)
            if words is not None:
                claim = caller_claim("base_model", words)
                each = (claim,) * max(len(bases or ()), 1)
                model.provenance["base_model"] = claims_entry(held=each)

        return step

    @staticmethod
    def card(text: str) -> Step:
        """The local model card with the front matter *text*."""

        def step(model: AiModelMetadata, folder: Path) -> None:
            card = f"---\n{text}\n---\n"
            (folder / "README.md").write_text(card, encoding="utf-8")
            ReadmeEnricher().enrich(model, model_dir=folder)

        return step

    @staticmethod
    def related(at: dict[int, tuple[str, ...]]) -> Step:
        """A library caller sets the words of relation *at* each index."""

        def step(model: AiModelMetadata, _: Path) -> None:
            model.base_model_relations_at = dict(at)

        return step

    @staticmethod
    def tags(base: str, *relations: str, card: str | None = None) -> Step:
        """The Hub relation tags of *base*, in tag order, and the relation
        the Hub's *card* states of each base model."""

        def step(model: AiModelMetadata, _: Path) -> None:
            tags = tuple(RelationTag(at, base, r) for at, r in enumerate(relations, 3))
            model.base_model_relations = {base: relations[0]}
            first = cm.Claim(
                field="base_model_relation",
                source=cm.SourceRef(
                    label="Hugging Face Hub API", kind=cm.KIND_REGISTRY
                ),
                asserter=cm.OTHER_PARTY,
                basis=cm.INFERRED,
            )
            model.provenance["base_model_relation"] = claims_entry(first)
            if card is not None:
                repo, stated = (
                    HubRepo("https://huggingface.co/org/me"),
                    CardRelation(card),
                )
                bases = model.base_models or []
                held = card_relation_statements(stated, bases, repo)
                model.base_model_relation_statements = held
                places = range(len(bases))
                model.base_model_relations_at = dict.fromkeys(places, (card,))
                mark_read(model)
            model.base_model_tag_relations = tag_statements(tags)

        return step

    @staticmethod
    def weights(matched: str) -> Step:
        """The weights match *matched*, held when it differs from the
        declared base model (the enricher asks no more when none is)."""

        def step(model: AiModelMetadata, _: Path) -> None:
            claim = cm.Claim(
                field="base_model_match",
                source=cm.SourceRef(
                    label="m.safetensors", kind=cm.KIND_ARTIFACT_CONTENT
                ),
                asserter=cm.SBOM_TOOL,
                basis=cm.DETECTED,
                method=cm.MATCHED,
                tool="kit 1.2.0",
                value=matched,
            )
            # pylint: disable-next=protected-access
            _enricher._record_conflict(model, claim)

        return step


def met(folder: Path, model: AiModelMetadata, *steps: Step) -> AiModelMetadata:
    """*model* after each of *steps*, settled as an assembler settles it."""
    for step in steps:
        step(model, folder)
    return with_caller_bases(model)


def claims_in(model: AiModelMetadata, field: str) -> tuple[cm.Claim, ...]:
    """The claims of the entry of *field* of *model*."""
    entry = model.provenance[field]
    assert isinstance(entry, cm.ClaimText)
    return tuple(entry_claims(entry) or ())


def conflicts_of(model: AiModelMetadata) -> list[cm.ConflictRecord]:
    """The records of the conflicts of the settled *model*."""
    return base_model_conflicts(model, own_name_key(model)).records


def _shown(record: cm.ConflictRecord) -> tuple[str, str, list[Row]]:
    """The field, the rule and the candidates of *record*, which is sound."""
    assert not cm.conflict_problems(record)
    ((slot, rule),) = record.rules
    assert slot == record.field
    rows: list[Row] = []
    for one in record.candidates:
        assert one.claim.source is not None and one.claim.value is not None
        agrees = [other.source for other in one.claim.agrees]
        rows.append((one.status, one.claim.value, one.claim.source.label, agrees))
    return record.field, rule, rows


def records_of(model: AiModelMetadata) -> list[tuple[str, str, list[Row]]]:
    """The field, the rule and the candidates of each record of *model*."""
    return [_shown(record) for record in conflicts_of(model)]
