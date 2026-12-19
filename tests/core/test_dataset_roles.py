# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.dataset_roles: a fine-tune's card datasets are
``finetunedOn``, with Pitloom's ``relation-implied`` claim on each dataset,
on a local card (enrichment) and on a Hub card; any other relation, no
relation or no base model leaves them ``trainedOn``, with no claim.

See also: :mod:`tests.core.test_base_models` (a card's relation) and
:mod:`tests.assemble.test_enrich_readme` (the rest of a local card).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.creation import CreationMetadata
from pitloom.core.dataset_metadata import DatasetMetadata, DatasetReference
from pitloom.core.dataset_roles import implied_dataset_role, imply_dataset_roles
from pitloom.core.legacy_entry import claims_entry
from pitloom.enrich.readme import ReadmeEnricher
from pitloom.extract.remote.huggingface import read_huggingface
from tests.extract.remote.hf_patches._hf_patches_base import (
    _make_card_data,
    _patch_hf_calls,
)

pytestmark = pytest.mark.platform  # a card written and read

_IMPLIED = (
    " | Asserter: sbom-tool | Method: synthesized | Technique: relation-implied"
    " | Basis: inferred"
)
_LOCAL = "Source: README.md | Kind: card | Location: #/base_model_relation"
_RELATION = cm.Claim(
    field="base_model_relation",
    source=cm.SourceRef(label="README.md", kind=cm.KIND_CARD, location="#/x"),
    asserter=cm.ORIGINATOR,
    basis=cm.DECLARED,
)


def _model(
    relation: str | None, bases: list[str] | None, stated: str | None = None
) -> AiModelMetadata:
    model = AiModelMetadata(name="m", base_models=bases, base_model_relation=relation)
    if stated is not None:
        model.provenance["base_model_relation"] = stated
    return model


@pytest.mark.parametrize(
    ("relation", "bases", "role"),
    [
        (None, ["o/b"], None),
        ("finetune", None, None),
        ("finetune", [], None),
        ("quantized", ["o/b"], None),
        ("merge", ["o/b"], None),
        ("adapter", ["o/b"], None),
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
    implied = implied_dataset_role(_model(relation, bases, claims_entry(_RELATION)))
    assert (implied and implied[0]) == role


@pytest.mark.parametrize(
    ("stated", "claim"),
    [
        (claims_entry(_RELATION), "Source: README.md | Kind: card | Location: #/x"),
        (None, None),
        ("Source: README.md | Method: yaml_frontmatter", None),
        (str(claims_entry(_RELATION)), None),
    ],
    ids=["claim", "absent", "older-form", "caller-text"],
)
def test_the_role_cites_the_relation_s_claim(
    stated: str | None, claim: str | None
) -> None:
    """One claim per model, whatever the number of bases; none, but the
    role still, when the relation has no claim of the claim model (a
    library caller's own text, even in the claim form, is kept as text)."""
    reference = DatasetReference("trainedOn", DatasetMetadata(name="o/d"))
    imply_dataset_roles(_model("finetune", ["o/a", "o/b"], stated), [reference])
    assert reference.relationship_type == "finetunedOn"
    held = reference.metadata.provenance
    assert ("relationship_type" in held) == (claim is not None)
    entry = held.get("relationship_type")
    assert entry == (None if claim is None else claim + _IMPLIED)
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
    ("o/d", "finetunedOn", _LOCAL + _IMPLIED),
    ("o/e", "finetunedOn", _LOCAL + _IMPLIED),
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
            f"base_model: M\nbase_model_relation: finetune\n{_TWO}",
            None,
            [("o/d", "trainedOn", None), ("o/e", "trainedOn", None)],
        ),
    ],
    ids=[
        "finetune",
        "two-bases",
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
    assert model.base_model_relation == relation
    assert _roles(model) == roles
    assert (("base_model_relation", relation) in fields) == (relation is not None)
    if relation is not None:
        assert model.provenance["base_model_relation"] == (
            _LOCAL + " | Asserter: originator | Basis: declared"
        )


def test_a_relation_the_model_states_stands(tmp_path: Path) -> None:
    held = _model("quantized", ["o/b"], claims_entry(_RELATION))
    model, fields = _enrich(
        tmp_path, f"base_model: o/b\nbase_model_relation: finetune\n{_TWO}", held
    )
    assert model.base_model_relation == "quantized"
    assert model.provenance["base_model_relation"] == claims_entry(_RELATION)
    assert "base_model_relation" not in dict(fields)
    assert {r.relationship_type for r in model.datasets} == {"trainedOn"}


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
            ("o/e", "finetunedOn", _LOCAL + _IMPLIED)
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


_TAGS = "Source: Hugging Face Hub API | Kind: registry | Location: #/tags/"


@pytest.mark.parametrize(
    ("base_model", "tags", "role", "claim"),
    [
        ("o/b", ["base_model:finetune:o/b"], "finetunedOn", _TAGS + "0" + _IMPLIED),
        (
            ["o/a", "o/b"],
            ["x", "base_model:finetune:o/a"],
            "finetunedOn",
            _TAGS + "1" + _IMPLIED,
        ),
        ("o/b", ["base_model:quantized:o/b"], "trainedOn", None),
        (None, ["base_model:finetune:o/b"], "trainedOn", None),
        ("o/b", [], "trainedOn", None),
    ],
    ids=["finetune", "two-bases", "quantized", "card-names-none", "no-tag"],
)
def test_a_hub_card_s_datasets_take_the_role_its_relation_implies(
    base_model: Any, tags: list[str], role: str, claim: str | None
) -> None:
    card = _make_card_data(base_model=base_model, datasets=["o/d", "o/e"])
    with _patch_hf_calls(card_data=card, hub_info={"id": "acme/m", "tags": tags}):
        model = read_huggingface("acme/m")
    assert [
        (r.relationship_type, r.metadata.provenance.get("relationship_type"))
        for r in model.datasets
    ] == [(role, claim)] * 2


def test_the_sbom_relates_a_fine_tune_to_its_card_datasets(tmp_path: Path) -> None:
    """The role SPDX 3.0.1 has no type for is ``other`` with its comment;
    the claim is on the dataset's package, at the default detail too."""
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
    assert "relationship_type: " + _LOCAL + _IMPLIED in dataset["comment"]
    edges = [
        e
        for e in graph
        if e["type"] == "Relationship" and e["to"] == [dataset["spdxId"]]
    ]
    assert [(e["relationshipType"], "finetunedOn" in e["comment"]) for e in edges] == [
        ("other", True)
    ]
    lineage = next(e for e in graph if e.get("relationshipType") == "descendantOf")
    assert lineage["comment"] == "base_model_relation:finetune"
