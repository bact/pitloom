# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What an enrichment fragment cannot carry onto the base document
(``field-not-recordable/fragment``: a dataset location;
``/fragment-base-model``: a base model's name or link;
``/fragment-relation``: a model card's relation to a base model the model
file names), each line ended by what records it on each surface (the hook
makes no fragment).

See also: :mod:`pitloom.messages._model_field` (the family's other
entries, and its catalogue order).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._surface import Twins
from pitloom.messages._types import Line, Message

__all__ = [
    "FIELD_NOT_RECORDABLE_FRAGMENT",
    "FIELD_NOT_RECORDABLE_FRAGMENT_BASE",
    "FIELD_NOT_RECORDABLE_FRAGMENT_RELATION",
    "FRAGMENT_BASE_LINK_LINES",
    "FRAGMENT_BASE_NAME_LINES",
    "FRAGMENT_BASE_RENAME_LINES",
    "FRAGMENT_DATASET_FILL_LINES",
    "FRAGMENT_RELATION_LINES",
]

_FRAGMENT_RECORDS: Final = ("loom model --enrich", "generate_model_sbom(enrich=True)")


def _fragment_lines(template: str) -> Twins[Line]:
    """The ``WARNING`` lines of what an enrichment fragment cannot record,
    as *template* says, ended by what records it on each surface (the hook
    makes no fragment)."""
    cli, library = (
        Line(level="WARNING", template=f"{template}; {records} records it")
        for records in _FRAGMENT_RECORDS
    )
    return Twins.no_hook(cli=cli, library=library)


#: A dataset location a local model card fills, which an enrichment
#: fragment cannot carry.
FRAGMENT_DATASET_FILL_LINES: Final = _fragment_lines(
    "DATASET=%(dataset)s: an enrichment fragment cannot carry its download "
    "location from the model card"
)

FIELD_NOT_RECORDABLE_FRAGMENT: Final = Message(
    code="field-not-recordable/fragment",
    condition="not-recordable",
    lines=FRAGMENT_DATASET_FILL_LINES.members,
    summary="A local model card gives the download location of a dataset "
    "the model file already names (a Hub dataset page). An enrichment "
    "fragment (loom enrich, enrich_model()) has no element it can merge "
    "into that dataset, so it cannot carry the location. Said once per "
    "dataset.",
    did="Wrote the fragment without the location; the model's SBOM made "
    "with enrichment (loom model --enrich, generate_model_sbom(enrich=True)) "
    "records it.",
    effect="thinner",
    actor="user",
    advice="Tell the user the merged SBOM lacks the dataset's location from "
    "the model card; generating the model's SBOM with enrichment, as the line "
    "says, records it. Do not run it for them.",
    subject_key="DATASET",
    since="0.25.2",
)

_FRAGMENT_KEPT: Final = (
    "FORMAT=%(format)s FILE=%(file)s: base model %(base)s names the one "
    "the model file states as %(kept_base)s; an enrichment fragment cannot "
)
#: A card's Hub id naming the base model a GGUF display name names, whose
#: package an enrichment fragment can neither rename nor link.
FRAGMENT_BASE_NAME_LINES: Final = _fragment_lines(
    _FRAGMENT_KEPT + "rename that package nor add its link"
)
#: The same, of a package that already has that link.
FRAGMENT_BASE_RENAME_LINES: Final = _fragment_lines(
    _FRAGMENT_KEPT + "rename that package"
)
#: A card's id naming a base model the model file names alike, with no link.
FRAGMENT_BASE_LINK_LINES: Final = _fragment_lines(
    "FORMAT=%(format)s FILE=%(file)s: base model %(base)s names the one "
    "the model file states as %(kept_base)s with no link; an enrichment "
    "fragment cannot add it"
)

FIELD_NOT_RECORDABLE_FRAGMENT_BASE: Final = Message(
    code="field-not-recordable/fragment-base-model",
    condition="not-recordable",
    lines=FRAGMENT_BASE_NAME_LINES.members
    + FRAGMENT_BASE_RENAME_LINES.members
    + FRAGMENT_BASE_LINK_LINES.members,
    summary="A local model card names, by a Hugging Face id, a base model "
    "the model file names another way (a GGUF display name llama.cpp wrote "
    "from that id) or with no link. The model's own SBOM names the package "
    "by the id, with its Hub link; an enrichment fragment (loom enrich, "
    "enrich_model()) cannot change the base document's package. Said once "
    "per base model, only for another name (not only another letter case), "
    "a link the package lacks, or both, as the line names.",
    did="Wrote the fragment with no second package and no second "
    "descendantOf: the merged SBOM keeps the package named and linked as "
    "the model file states it; the model's SBOM made with enrichment (loom "
    "model --enrich, generate_model_sbom(enrich=True)) names it by the id, "
    "with its link.",
    effect="thinner",
    actor="user",
    advice="Tell the user the merged SBOM names that base model as the model "
    "file does (the line says whether its name, its link or both differ); "
    "generating the model's SBOM with enrichment, as the line says, records "
    "both. Do not run it for them.",
    subject_key="FILE",
    since="0.26.0",
)

#: A relation a run states of a base model the base document drew without
#: it, which an enrichment fragment cannot add to its descendantOf.
FRAGMENT_RELATION_LINES: Final = _fragment_lines(
    "FORMAT=%(format)s FILE=%(file)s: base model %(base)s, which the model "
    "file states, is stated with a relation the model file does not state; "
    "an enrichment fragment cannot add it"
)

FIELD_NOT_RECORDABLE_FRAGMENT_RELATION: Final = Message(
    code="field-not-recordable/fragment-relation",
    condition="not-recordable",
    lines=FRAGMENT_RELATION_LINES.members,
    summary="A local model card states how the model was derived (its "
    "base_model_relation) from a base model the model file also names (the "
    "card names that base, or names no base model at all), and "
    "the model file states no such relation. The model's own SBOM puts the "
    "relation on that base model's relationships; an enrichment fragment "
    "(loom enrich, enrich_model()) cannot change the relationships the base "
    "document holds. A base model only the card names is drawn in the "
    "fragment, with the relation. Said once per base model.",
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
