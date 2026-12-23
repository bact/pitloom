# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What an enrichment fragment cannot carry onto the base document
(``field-not-recordable/fragment``: a dataset location;
``/fragment-base-model``: a base model's name or link), each line
ended by what records it on each surface (the hook makes no fragment); and
what a merge of one does not record (``/fragment-merge``).

See also: :mod:`pitloom.messages._model_field` (the family's other
entries, and its catalogue order).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._fragments import MERGE_PREFIX
from pitloom.messages._surface import Twins
from pitloom.messages._types import Line, Message

__all__ = [
    "BASE_FACTS_NOT_RECORDED_LINE",
    "FIELD_NOT_RECORDABLE_FRAGMENT",
    "FIELD_NOT_RECORDABLE_FRAGMENT_BASE",
    "FIELD_NOT_RECORDABLE_MERGE",
    "FRAGMENT_BASE_LINK_LINES",
    "FRAGMENT_BASE_NAME_LINES",
    "FRAGMENT_BASE_RENAME_LINES",
    "FRAGMENT_DATASET_FILL_LINES",
    "LINEAGE_NOT_RECORDED_LINE",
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

#: An enrichment of a model that is one of several of its name.
LINEAGE_NOT_RECORDED_LINE: Final = Line(
    level="WARNING",
    template=f"{MERGE_PREFIX}ELEMENT=%(spdx_id)s: several models are named "
    "%(name)s; its enrichment fragment's base models not recorded; use an ID "
    "registry, or enrich when generating the SBOM",
)
#: What a fragment states of a base model that the document describes.
BASE_FACTS_NOT_RECORDED_LINE: Final = Line(
    level="INFO",
    template=f"{MERGE_PREFIX}ELEMENT=%(spdx_id)s: a fragment states more of "
    "this base model than the document that describes it; not recorded: %(fields)s",
)

FIELD_NOT_RECORDABLE_MERGE: Final = Message(
    code="field-not-recordable/fragment-merge",
    condition="not-recordable",
    lines=(LINEAGE_NOT_RECORDED_LINE, BASE_FACTS_NOT_RECORDED_LINE),
    summary="WARNING: an enrichment fragment made with no ID registry is of "
    "one of several models of one name, and nothing in it says which. INFO: "
    "a fragment relates a model to a base model the document describes, and "
    "states properties of it that its description lacks.",
    did="WARNING: left out the fragment's relationships to base models, and "
    "their packages; its other statements are on the first model of that "
    "name. INFO: drew the relationship to the described model and left its "
    "package as it is.",
    effect="thinner",
    actor="user",
    advice="Tell the user, for the WARNING, which model lacks its card's base "
    "models: an ID registry (loom id generate) for both the SBOM and the "
    "fragment, or enrichment while the SBOM is generated, records them. For "
    "the INFO there is nothing to fix. Do not run either for them.",
    subject_key="ELEMENT",
    since="0.26.0",
)
