# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What is said of how a model was derived from its base models: a
Hugging Face Hub relation tag naming no base model the model states
(``model-field-conflict/base-relation-tag``); a relation an enrichment
fragment cannot add to a base model the base document drew
(``field-not-recordable/fragment-relation``).

See also: :mod:`pitloom.messages._model_field` (the family's other
entries) and :mod:`pitloom.assemble.spdx3._ai_base_model` (the lineage
that says it).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._surface import Twins
from pitloom.messages._types import Line, Message

#: A Hub relation tag names no base model the model states.
BASE_RELATION_TAG_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: %(number)s Hub relation tag(s) "
    "name no base model the model states, the first %(base)s; its relation "
    "is on no edge",
)
MODEL_FIELD_CONFLICT_BASE_RELATION_TAG: Final = Message(
    code="model-field-conflict/base-relation-tag",
    condition="conflict",
    lines=(BASE_RELATION_TAG_LINE,),
    summary="A Hugging Face Hub model's base_model:<relation>:<id> tag "
    "names a base model its card does not state: in most such repositories "
    "the base model was renamed on the Hub after the card named it. Said "
    "once per model.",
    did="Put the tag's relation on no relationship: a tag names no base "
    "model of its own, and no stated base model is the one it names. The "
    "line counts such tags and names the first, credentials masked.",
    effect="none",
    actor="none",
    advice="Nothing to do: the base models the card states are linked; a "
    "relation the tag alone gives is not recorded.",
    subject_key="FILE",
    since="0.26.0",
)

_FRAGMENT_RELATION: Final = (
    "FORMAT=%(format)s FILE=%(file)s: base model %(base)s, which the model "
    "file states, is stated with a relation the model file does not state; "
    "an enrichment fragment cannot add it; "
)

#: A relation a run states of a base model the base document drew without
#: it, ended by what records it on each surface (the hook makes no
#: fragment).
FRAGMENT_BASE_RELATION_LINES: Final = Twins.no_hook(
    cli=Line(
        level="WARNING", template=_FRAGMENT_RELATION + "loom model --enrich records it"
    ),
    library=Line(
        level="WARNING",
        template=_FRAGMENT_RELATION + "generate_model_sbom(enrich=True) records it",
    ),
)
FIELD_NOT_RECORDABLE_FRAGMENT_BASE_RELATION: Final = Message(
    code="field-not-recordable/fragment-relation",
    condition="not-recordable",
    lines=FRAGMENT_BASE_RELATION_LINES.members,
    summary="A local model card states how the model was derived (its "
    "base_model_relation) from a base model the model file also names, and "
    "the model file states no such relation. The model's own SBOM puts the "
    "relation on that base model's relationships; an enrichment fragment "
    "(loom enrich, enrich_model()) cannot change the relationships the base "
    "document holds. Said once per base model.",
    did="Wrote the fragment with no second relationship to that base model: "
    "the merged SBOM keeps the relationships the model file states; the "
    "model's SBOM made with enrichment (loom model --enrich, "
    "generate_model_sbom(enrich=True)) carries the relation.",
    effect="thinner",
    actor="user",
    advice="Tell the user the merged SBOM lacks the model card's relation to "
    "that base model; generating the model's SBOM with enrichment, as the "
    "line says, records it. Do not run it for them.",
    subject_key="FILE",
    since="0.26.0",
)

ENTRIES: Final = (
    MODEL_FIELD_CONFLICT_BASE_RELATION_TAG,
    FIELD_NOT_RECORDABLE_FRAGMENT_BASE_RELATION,
)
