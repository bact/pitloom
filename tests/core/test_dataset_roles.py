# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.dataset_roles: the card datasets of a fine-tune
or an adapter are ``finetunedOn``, with Pitloom's ``relation-implied``
claim on each dataset, on a local card (enrichment) and on a Hub card; any
other relation, no relation or no base model leaves them ``trainedOn``,
with no claim. The relation is each drawn base model's own.

See also: :mod:`tests.core.test_dataset_roles_bases` (several base
models, the Hub route), :mod:`tests.core.test_base_models` (a card's
relation) and :mod:`tests.assemble.test_enrich_readme` (the rest of a
local card).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses
import json
import logging
from pathlib import Path

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.creation import CreationMetadata
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.dataset_roles import implied_dataset_role, imply_dataset_roles
from pitloom.core.legacy_entry import claims_entry
from pitloom.enrich.readme import ReadmeEnricher
from tests.core._dataset_roles_support import (
    CARD_ADAPTER,
    CARD_FT,
    IMPLIED,
    LOCAL,
    OTHER_KIND,
    RELATION,
    model_with,
)

pytestmark = pytest.mark.platform  # a card written and read


@pytest.mark.parametrize(
    ("relation", "bases", "role"),
    [
        (None, ["o/b"], None),
        ("finetune", None, None),
        ("finetune", [], None),
        ("quantized", ["o/b"], None),
        ("merge", ["o/b"], None),
        ("adapter", ["o/b"], "finetunedOn"),
        ("finetune", ["o/b"], "finetunedOn"),
        ("finetune", ["o/a", "o/b"], "finetunedOn"),
        ("finetune", ["M"], None),
        ("finetune", ["https://huggingface.co/m"], None),
        ("finetune", [" "], None),
        ("finetune", ["m", " ", "o/b"], "finetunedOn"),
    ],
    ids=[
        "no-relation",
        "no-base",
        "base-none",
        "quantized",
        "merge",
        "adapter",
        "finetune",
        "two-bases",
        "self-named",
        "self-url",
        "blank",
        "one-drawn",
    ],
)
def test_the_role_a_relation_implies(
    relation: str | None, bases: list[str] | None, role: str | None
) -> None:
    """No role without a base the SBOM draws: a base naming the model
    itself (``m``, in any letter case or as its Hub URL) or a blank one is
    not drawn."""
    implied = implied_dataset_role(model_with(relation, bases, claims_entry(RELATION)))
    assert (implied and implied[0]) == role


@pytest.mark.parametrize(
    ("stated", "claim"),
    [
        (
            claims_entry(RELATION),
            "Source: README.md | Kind: card | Location: #/x" + IMPLIED + CARD_FT,
        ),
        (
            claims_entry(OTHER_KIND),
            "Source: m.gguf | Kind: artifact-content | Location: k"
            + IMPLIED
            + " | Note: derivation: finetune",
        ),
        (
            claims_entry(
                OTHER_KIND,
                dataclasses.replace(
                    OTHER_KIND,
                    source=cm.SourceRef(
                        label="m.gguf", kind=cm.KIND_ARTIFACT_CONTENT, location="k2"
                    ),
                ),
            ),
            "Source: m.gguf | Kind: artifact-content | Location: k"
            + IMPLIED
            + " | Note: derivation: finetune",
        ),
        (
            claims_entry(OTHER_KIND, RELATION),
            "Source: README.md | Kind: card | Location: #/x" + IMPLIED + CARD_FT,
        ),
        (None, None),
        ("Source: README.md | Method: yaml_frontmatter", None),
        (str(claims_entry(RELATION)), None),
    ],
    ids=[
        "claim",
        "other-kind",
        "two-other-kind",
        "card-after-file",
        "absent",
        "older-form",
        "caller-text",
    ],
)
def test_the_role_cites_the_relation_s_claim(
    stated: str | None, claim: str | None
) -> None:
    """One claim per model, whatever the number of bases; none, but the
    role still, when the relation has no claim of the claim model (a
    library caller's own text, even in the claim form, is kept as text)."""
    reference = DatasetReference("trainedOn", DatasetMetadata(name="o/d"))
    imply_dataset_roles(model_with("finetune", ["o/a", "o/b"], stated), [reference])
    assert reference.relationship_type == "finetunedOn"
    held = reference.metadata.provenance
    assert ("relationship_type" in held) == (claim is not None)
    entry = held.get("relationship_type")
    assert entry == claim
    if entry is not None:
        assert isinstance(entry, cm.ClaimText)
        parsed = cm.parse_claim_string(entry, field="relationship_type")
        assert not parsed.problems
        assert not cm.claim_problems(parsed.claim)


def _enrich(
    tmp_path: Path, card: str, model: AiModelMetadata | None = None
) -> tuple[AiModelMetadata, list[tuple[str, object]]]:
    (tmp_path / "README.md").write_text(f"---\n{card}---\n\n# m\n", encoding="utf-8")
    model = model or AiModelMetadata(name="m")
    result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    return model, [(f.field, f.after) for f in result.fields]


def _roles(model: AiModelMetadata) -> list[tuple[str, str, str | None]]:
    return [
        (
            r.metadata.name,
            r.relationship_type,
            r.metadata.provenance.get("relationship_type"),
        )
        for r in model.datasets
    ]


#: Two datasets, one of them twice in two letter cases, and an entry that
#: is no string.
_TWO = "datasets: [o/d, O/D, 5, o/e]\n"
_FINETUNED = [
    ("o/d", "finetunedOn", LOCAL + IMPLIED + CARD_FT),
    ("o/e", "finetunedOn", LOCAL + IMPLIED + CARD_FT),
]


@pytest.mark.parametrize(
    ("card", "relation", "roles"),
    [
        (
            f"base_model: o/b\nbase_model_relation: finetune\n{_TWO}",
            "finetune",
            _FINETUNED,
        ),
        (
            f"base_model: [o/a, o/b]\nbase_model_relation: ' finetune '\n{_TWO}",
            "finetune",
            _FINETUNED,
        ),
        (
            f"base_model: o/b\nbase_model_relation: adapter\n{_TWO}",
            "adapter",
            [
                (name, "finetunedOn", LOCAL + IMPLIED + CARD_ADAPTER)
                for name in ("o/d", "o/e")
            ],
        ),
        (
            f"base_model: o/b\nbase_model_relation: quantized\n{_TWO}",
            "quantized",
            [("o/d", "trainedOn", None), ("o/e", "trainedOn", None)],
        ),
        (
            f"base_model_relation: finetune\n{_TWO}",
            None,
            [("o/d", "trainedOn", None), ("o/e", "trainedOn", None)],
        ),
        (
            f"base_model: []\nbase_model_relation: finetune\n{_TWO}",
            None,
            [("o/d", "trainedOn", None), ("o/e", "trainedOn", None)],
        ),
        (
            f"base_model: o/b\nbase_model_relation: fine-tune\n{_TWO}",
            None,
            [("o/d", "trainedOn", None), ("o/e", "trainedOn", None)],
        ),
        (
            f"base_model: o/b\nbase_model_relation: [finetune]\n{_TWO}",
            None,
            [("o/d", "trainedOn", None), ("o/e", "trainedOn", None)],
        ),
        (
            "base_model: o/b\nbase_model_relation: finetune\ndatasets: []\n",
            "finetune",
            [],
        ),
        ("base_model: o/b\nbase_model_relation: finetune\n", "finetune", []),
        (
            # Recorded of the card's statement, which draws no base model.
            f"base_model: M\nbase_model_relation: finetune\n{_TWO}",
            "finetune",
            [("o/d", "trainedOn", None), ("o/e", "trainedOn", None)],
        ),
    ],
    ids=[
        "finetune",
        "two-bases",
        "adapter",
        "quantized",
        "no-base",
        "base-none",
        "unknown-word",
        "not-a-string",
        "datasets-empty",
        "datasets-absent",
        "self-named",
    ],
)
def test_a_local_card_s_datasets_take_the_role_its_relation_implies(
    tmp_path: Path,
    card: str,
    relation: str | None,
    roles: list[tuple[str, str, str | None]],
) -> None:
    model, fields = _enrich(tmp_path, card)
    # The card's relation is stated of each base model the card names.
    assert {w for held in model.base_model_relations_at.values() for w in held} == (
        set() if relation is None else {relation}
    )
    assert _roles(model) == roles
    assert (("base_model_relation", relation) in fields) == (relation is not None)
    if relation is not None:
        assert model.provenance["base_model_relation"] == (
            LOCAL + " | Asserter: originator | Basis: declared"
        )


def test_the_card_s_relation_of_its_base_gives_the_role(tmp_path: Path) -> None:
    """A library caller's relation is of every base model no statement
    states one of; the card's of its base model stands for that base, so
    the role follows the relation its edge carries, both claims kept."""
    held = model_with("quantized", ["o/b"], claims_entry(RELATION))
    model, fields = _enrich(
        tmp_path, f"base_model: o/b\nbase_model_relation: finetune\n{_TWO}", held
    )
    assert model.base_model_relation == "quantized"
    assert model.base_model_relations_at == {0: ("finetune",)}
    assert model.provenance["base_model_relation"].splitlines() == [
        str(claims_entry(RELATION)),
        LOCAL + " | Asserter: originator | Basis: declared",
    ]
    assert ("base_model_relation", "finetune") in fields
    assert {r.relationship_type for r in model.datasets} == {"finetunedOn"}


@pytest.mark.parametrize(
    ("held_role", "relation", "said"),
    [
        ("trainedOn", "finetune", True),
        ("testedOn", "finetune", True),
        ("finetunedOn", "finetune", False),
        ("trainedOn", "quantized", False),
    ],
    ids=["trained", "tested", "same-role", "no-role-implied"],
)
def test_a_dataset_the_model_names_keeps_its_role(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    held_role: str,
    relation: str,
    said: bool,
) -> None:
    """A card naming a dataset the model file names fills it, and does not
    retype it, said once where the role implied differs; the card's other
    dataset takes the implied role."""
    held = AiModelMetadata(
        name="m",
        datasets=[DatasetReference(held_role, DatasetMetadata(name="o/d"))],
    )
    with caplog.at_level(logging.INFO, logger="pitloom"):
        model, _ = _enrich(
            tmp_path, f"base_model: o/b\nbase_model_relation: {relation}\n{_TWO}", held
        )
    implied = relation == "finetune"
    assert _roles(model) == [
        ("o/d", held_role, None),
        (
            ("o/e", "finetunedOn", LOCAL + IMPLIED + CARD_FT)
            if implied
            else ("o/e", "trainedOn", None)
        ),
    ]
    lines = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", "") == "model-field-conflict/card-dataset-role"
    ]
    assert len(lines) == said
    for line in lines:
        assert "README.md" in line and "DATASET='o/d'" in line
        assert (
            f"another role for its datasets, the model file states '{held_role}'"
            in line
        )
        assert line.endswith("; the model file's statement kept")


def test_the_sbom_relates_a_fine_tune_to_its_card_datasets(tmp_path: Path) -> None:
    """The role SPDX 3.0.1 has no type for is its nearest true type,
    ``trainedOn``, with a comment naming it; the claim is on the dataset's
    package, at the default detail too."""
    (tmp_path / "m.gguf").write_bytes(b"GGUF" + b"\0" * 20)
    (tmp_path / "README.md").write_text(
        "---\nbase_model: o/b\nbase_model_relation: finetune\ndatasets: [o/d]\n---\n",
        encoding="utf-8",
    )
    graph = json.loads(
        generate_model_sbom(
            tmp_path / "m.gguf",
            enrich=True,
            creation_metadata=CreationMetadata(
                creation_datetime="2026-01-01T00:00:00Z"
            ),
        )
    )["@graph"]
    dataset = next(e for e in graph if e["type"] == "dataset_DatasetPackage")
    assert "relationship_type: " + LOCAL + IMPLIED + CARD_FT in dataset["comment"]
    edges = [
        e
        for e in graph
        if e["type"] == "Relationship" and e["to"] == [dataset["spdxId"]]
    ]
    assert [(e["relationshipType"], e.get("comment")) for e in edges] == [
        ("trainedOn", "dataset role: finetunedOn")
    ]
    lineage = next(e for e in graph if e.get("relationshipType") == "descendantOf")
    assert lineage["comment"] == "derivation: finetune"
