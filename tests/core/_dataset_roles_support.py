# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the dataset-role tests share: the claim a role carries, a
relation's claim and a model stating a relation.

See also: :mod:`tests.core.test_dataset_roles` and
:mod:`tests.core.test_dataset_roles_bases`.
"""

from __future__ import annotations

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata

IMPLIED = (
    " | Asserter: sbom-tool | Method: synthesized | Technique: relation-implied"
    " | Basis: inferred"
)
LOCAL = "Source: README.md | Kind: card | Location: #/base_model_relation"
CARD_FT = " | Note: derivation: finetune (card-stated)"
HUB_FT = " | Note: derivation: finetune (Hub tag only)"
CARD_ADAPTER = " | Note: derivation: adapter (card-stated)"
RELATION = cm.Claim(
    field="base_model_relation",
    source=cm.SourceRef(label="README.md", kind=cm.KIND_CARD, location="#/x"),
    asserter=cm.ORIGINATOR,
    basis=cm.DECLARED,
)
OTHER_KIND = cm.Claim(
    field="base_model_relation",
    source=cm.SourceRef(label="m.gguf", kind=cm.KIND_ARTIFACT_CONTENT, location="k"),
    asserter=cm.ORIGINATOR,
    basis=cm.DECLARED,
)


def model_with(
    relation: str | None,
    bases: list[str] | None,
    stated: str | None = None,
    tags: dict[str, str] | None = None,
) -> AiModelMetadata:
    """A model named ``m`` stating *bases*, the one *relation* and the
    relation *tags*; *stated*: the provenance entry of its relation."""
    model = AiModelMetadata(
        name="m",
        base_models=bases,
        base_model_relation=relation,
        base_model_relations=tags,
    )
    if stated is not None:
        model.provenance["base_model_relation"] = stated
    return model
