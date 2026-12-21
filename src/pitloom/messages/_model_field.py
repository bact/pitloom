# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model read whole but for some of its fields: a part the reader could
not read (``model-field-unreadable``), a key the file states twice
(``model-field-conflict``; with ``/card-base-models``, a local model
card's base models against the model file's; with
``/base-model-spelling``, two spellings of one base model), a field
SPDX 3.0.1 has no property for (``field-not-recordable``; with
``/fragment``, a dataset location an enrichment fragment cannot carry), a
value its property cannot hold
(``model-field-invalid``), a base model that is the model itself
(``model-field-invalid/own-base``) and one whose ``.`` or ``..`` part
keeps it from naming a Hub model (``model-field-invalid/base-dot-segment``).

A reader's line names no model: the scan puts
:data:`~pitloom.messages.RELAY_FRAME` (``FORMAT=<fmt> FILE=<path>: ``)
before it.

See also: :mod:`pitloom.messages._model_stub` (a model not read at all) and
:mod:`pitloom.extract.ai_model.unrecordable` (the elements SPDX 3.0.1 cannot
record).
"""

from __future__ import annotations

from typing import Final

from pitloom.logging_config import field_loss_suffix
from pitloom.messages._surface import Twins
from pitloom.messages._types import Line, Message

#: What a line ends in: the fields left unset.
_SKIPPED: Final = field_loss_suffix("skipped", "%(fields)s")
#: What a line ends in: the fields recorded weaker.
_DEGRADED: Final = field_loss_suffix("degraded", "%(fields)s")


#: The release that first prints the lines that began "Failed to" in lower
#: case, as every other line begins.
_LOWER_SINCE: Final = "0.25.0"


def _skipped(template: str, since: str | None = None) -> Line:
    """A ``WARNING`` line: *template*, then the fields left unset."""
    return Line(level="WARNING", template=template + _SKIPPED, since=since)


FASTTEXT_ARGS_LINE: Final = _skipped(
    "failed to read fastText model.f.getArgs(): %(error)s", _LOWER_SINCE
)
FASTTEXT_LABELS_LINE: Final = _skipped(
    "failed to read fastText model labels: %(error)s", _LOWER_SINCE
)
FASTTEXT_QUANT_LINE: Final = _skipped(
    "failed to read fastText model.f.isQuant(): %(error)s", "0.25.2"
)
#: fickling refused the pickle (shared by the bound and the parse).
FICKLING_PARSE_LINE: Final = _skipped(
    "fickling failed to parse pickle bytes: %(error)s"
)
FICKLING_WALK_LINE: Final = _skipped(
    "fickling parsed pickle but AST walk failed: %(error)s"
)
#: A PyTorch archive's pickle member, *name* the provenance source.
PICKLE_MEMBER_LINE: Final = _skipped(
    "failed to inspect %(entry)s in %(name)s: %(error)s", _LOWER_SINCE
)
PT2_META_LINE: Final = _skipped(
    "failed to parse PT2 metadata entry %(entry)s: %(error)s", _LOWER_SINCE
)
PT2_EXTRA_LINE: Final = _skipped(
    "failed to read PT2 extra file %(entry)s: %(error)s", _LOWER_SINCE
)
PT2_TAGS_LINE: Final = Line(
    level="WARNING",
    template="failed to parse PT2 extra/tags as JSON: %(error)s" + _DEGRADED,
    since=_LOWER_SINCE,
)
PT2_GRAPH_LINE: Final = _skipped(
    "failed to parse PT2 model graph %(entry)s: %(error)s", _LOWER_SINCE
)
PT2_VERSION_LINE: Final = _skipped(
    "failed to read PT2 %(entry)s: %(error)s", _LOWER_SINCE
)
#: A Keras or HDF5 root attribute that h5py cannot read.
ATTRIBUTE_LINE: Final = _skipped("%(part)s attribute cannot be read; %(error)s")
#: A ``model_config`` part not as Keras writes it, the raw text kept.
CONFIG_RAW_LINE: Final = _skipped(
    "%(part)s %(error)s; kept as properties.model_config_raw"
)
#: As :data:`CONFIG_RAW_LINE`, the raw text cut to its cap.
CONFIG_RAW_CUT_LINE: Final = _skipped(
    "%(part)s %(error)s; kept as properties.model_config_raw, the first "
    "%(limit)s of %(number)s characters"
)
#: A ``model_config`` part not as Keras writes it, after some fields.
CONFIG_KEPT_LINE: Final = _skipped(
    "%(part)s %(error)s; the fields read before it are kept"
)
#: A ``training_config`` part not as Keras writes it.
TRAINING_CONFIG_LINE: Final = _skipped("%(part)s %(error)s; reading stopped there")
#: A JSON member of a ``.keras`` archive (``config.json``) that does not
#: parse, or whose top level is no object.
KERAS_MEMBER_LINE: Final = _skipped(
    "%(part)s %(error)s; the other archive members are read"
)

#: A GGUF ``general.base_model.count`` that is no whole number of 0 or more.
GGUF_BASE_COUNT_LINE: Final = _skipped(
    "GGUF key %(entry)s is not a count of 0 or more", "0.26.0"
)

MODEL_FIELD_UNREADABLE: Final = Message(
    code="model-field-unreadable",
    condition="unreadable",
    lines=(
        FASTTEXT_ARGS_LINE,
        FASTTEXT_LABELS_LINE,
        FASTTEXT_QUANT_LINE,
        FICKLING_PARSE_LINE,
        FICKLING_WALK_LINE,
        PICKLE_MEMBER_LINE,
        PT2_META_LINE,
        PT2_EXTRA_LINE,
        PT2_TAGS_LINE,
        PT2_GRAPH_LINE,
        PT2_VERSION_LINE,
        ATTRIBUTE_LINE,
        CONFIG_RAW_LINE,
        CONFIG_RAW_CUT_LINE,
        CONFIG_KEPT_LINE,
        TRAINING_CONFIG_LINE,
        KERAS_MEMBER_LINE,
        GGUF_BASE_COUNT_LINE,
    ),
    summary="A model reader read the file but not one of its parts (a fastText "
    "call, a PyTorch pickle, a PT2 archive member, a Keras or HDF5 attribute "
    "or config, a GGUF base-model count that is no whole number of 0 or "
    "more): the fields the line names are not recorded, or are recorded "
    "weaker.",
    did="Recorded the rest of the model; the line names the fields skipped "
    "(not recorded) or degraded (kept in a weaker form, such as raw text), and "
    "what the reader reported.",
    effect="thinner",
    actor="user",
    advice="Tell the user which model and which fields the SBOM lacks, and "
    "what the reader reported, as the line says: a damaged or unusual file, or "
    "a format version Pitloom does not read. The rest of the model is read. Do "
    "not edit or replace the file for them.",
    since="0.23.0",
)

GGUF_LENGTH_LINE: Final = Line(
    level="WARNING",
    template="GGUF key %(entry)s is in the file; the length of array %(name)s "
    "is not a property",
)
#: *name*: the first keys, each cut short, ``, ...`` after them when more.
ONNX_REPEATED_LINE: Final = Line(
    level="WARNING",
    template="ONNX metadata_props: %(number)s key(s) appear more than once; "
    "kept the last value of each: %(name)s",
)
MODEL_FIELD_CONFLICT: Final = Message(
    code="model-field-conflict",
    condition="conflict",
    lines=(GGUF_LENGTH_LINE, ONNX_REPEATED_LINE),
    summary="A model states one key twice: a GGUF file states the length of "
    "an array as a key of its own, or an ONNX file repeats a metadata_props "
    "key.",
    did="Recorded what the file's own reader sees: the GGUF key as the file "
    "states it, not the length Pitloom would derive; the last value of each "
    "repeated ONNX key, as protobuf keeps it.",
    effect="none",
    actor="none",
    advice="the SBOM states what the model's own reader sees; the other value "
    "is still in the model.",
    since="0.23.0",
)

#: A local model card and the model file state different base models.
CARD_BASES_DIFFER_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model card and model file differ on %(number)s "
    "base model(s); each either names linked, the difference recorded",
)
MODEL_FIELD_CONFLICT_CARD_BASE_MODELS: Final = Message(
    code="model-field-conflict/card-base-models",
    condition="conflict",
    lines=(CARD_BASES_DIFFER_LINE,),
    summary="An enrichment run (--enrich, loom enrich) read a local model "
    "card whose base_model names base models the model file does not, or "
    "the other way round, both stating something: a GGUF file's "
    "general.base_model.* entries or its general.source.* (the model it "
    "was converted from). A count of 0 is a statement (llama.cpp writes it "
    "when the converted model's own card names no base, or one it cannot "
    "read), as is a card's empty list; a source that states nothing is no "
    "difference. In most such repositories the file names the bases of the "
    "model it was converted from, and the card the model itself.",
    did="Linked every base model either names (one descendantOf each; it "
    "claims an ancestor, not a direct parent), the card's "
    "base_model_relation only on the card's ones; recorded each statement "
    "of both in the conflict record of base_model, a base model only the "
    "file names labelled as a probable base of the model it was converted "
    "from. The line names the card and how many base models one of them "
    "states alone.",
    effect="none",
    actor="user",
    advice="Tell the user that the card and the model file name different "
    "base models and that the SBOM links each, with the difference in the "
    "conflict record; a base model only the file names is likely one "
    "generation further back. Do not edit the file or the card for them.",
    subject_key="FILE",
    since="0.26.0",
)

#: Two spellings of one base model a model states, drawn as one package.
BASE_MODEL_SPELLING_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: base model %(base)s (from "
    "%(base_source)s) is %(kept_base)s (from %(kept_source)s) spelt another "
    "way; one package and one descendantOf kept",
)
#: Two spellings of one base model that differ only in a masked value.
BASE_MODEL_MASKED_SPELLING_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: base model %(base)s (from "
    "%(base_source)s) and the one from %(kept_source)s differ only in a "
    "masked value; one package and one descendantOf kept",
)
#: One statement naming several base models that differ by a version or
#: an organisation (a card's id beside two releases a GGUF file states).
BASE_MODEL_SHARED_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: base model %(base)s (from "
    "%(base_source)s) names each of %(kept_bases)s; no package of its own",
)
MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING: Final = Message(
    code="model-field-conflict/base-model-spelling",
    condition="conflict",
    lines=(
        BASE_MODEL_SPELLING_LINE,
        BASE_MODEL_MASKED_SPELLING_LINE,
        BASE_MODEL_SHARED_LINE,
    ),
    summary="A model states one base model in two spellings: two letter "
    "cases of a Hugging Face id, a Hub URL and the id it names, a Hub model "
    "and its default branch (@main, /tree/main), a revision percent-encoded "
    "or not, two URLs that differ only in the case of the scheme or host, a "
    "default or empty port, an empty query or a credential's value, a "
    "GGUF display name and the card id llama.cpp wrote it from. Or one "
    "statement (a card's id) names several base models that differ by a "
    "version or an organisation (two releases a GGUF file states). Said "
    "once per spelling and model.",
    did="Drew one base model package and one descendantOf to it, whatever "
    "the order: drawn from a spelling that names a Hugging Face model (a "
    "stated URL over the id it names, its locator kept; of letter cases the "
    "least); each spelling keeps its own claim of base_model. The line names "
    "the other spelling and the one spelt as the package's name, else the "
    "one it is drawn from (credentials masked), each with the file that "
    "states it; when the two differ only in a "
    "value the line masks, it names the other one and both files. A "
    "statement that names several base models adds no package: the line "
    "names each, with the version and organisation stated of it.",
    effect="none",
    actor="none",
    advice="Nothing to do: the spellings name one base model, recorded "
    "once; each statement keeps its own claim.",
    subject_key="FILE",
    since="0.26.0",
)

FIELD_NOT_RECORDABLE: Final = Message(
    code="field-not-recordable",
    condition="not-recordable",
    lines=(
        Line(
            level="INFO",
            template="FORMAT=%(format)s FILE=%(file)s: no SPDX 3.0.1 property: "
            "%(elements)s",
        ),
    ),
    summary="A model holds a value for a G7 SBOM for AI element that SPDX "
    "3.0.1 has no property for (the model architecture).",
    did="Wrote the value in the broader property the line names "
    "(ai_typeOfModel, after the type), or did not record it; the SBOM is "
    "otherwise unchanged.",
    effect="weaker",
    actor="none",
    advice="SPDX 3.0.1 has no property for the element; the line says where its "
    "value is written, if anywhere.",
    subject_key="FILE",
    since="0.23.0",
)

_FRAGMENT_FILL: Final = (
    "DATASET=%(dataset)s: an enrichment fragment cannot carry its download "
    "location from the model card; "
)
#: A dataset location a local model card fills, which an enrichment
#: fragment cannot carry, ended by what records it on each surface (the
#: hook makes no fragment).
FRAGMENT_DATASET_FILL_LINES: Final = Twins.no_hook(
    cli=Line(
        level="WARNING", template=_FRAGMENT_FILL + "loom model --enrich records it"
    ),
    library=Line(
        level="WARNING",
        template=_FRAGMENT_FILL + "generate_model_sbom(enrich=True) records it",
    ),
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
_FRAGMENT_RECORDS: Final = ("loom model --enrich", "generate_model_sbom(enrich=True)")


def _fragment_base(template: str) -> Twins[Line]:
    """The lines of a base model an enrichment fragment cannot record as
    *template* says, ended by what records it on each surface (the hook
    makes no fragment)."""
    cli, library = (
        Line(level="WARNING", template=f"{template}; {records} records it")
        for records in _FRAGMENT_RECORDS
    )
    return Twins.no_hook(cli=cli, library=library)


#: A card's Hub id naming the base model a GGUF display name names, whose
#: package an enrichment fragment can neither rename nor link.
FRAGMENT_BASE_NAME_LINES: Final = _fragment_base(
    _FRAGMENT_KEPT + "rename that package nor add its link"
)
#: The same, of a package that already has that link.
FRAGMENT_BASE_RENAME_LINES: Final = _fragment_base(
    _FRAGMENT_KEPT + "rename that package"
)
#: A card's id naming a base model the model file names alike, with no link.
FRAGMENT_BASE_LINK_LINES: Final = _fragment_base(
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

#: A release time stated (a Hub revision's, or a library caller's
#: ``AiModelMetadata.release_time``) that is not an ISO 8601 time.
RELEASE_TIME_LINE: Final = Line(
    level="WARNING",
    template="FORMAT=%(format)s FILE=%(file)s: release time is not ISO 8601; left out",
)

MODEL_FIELD_INVALID: Final = Message(
    code="model-field-invalid",
    condition="invalid",
    lines=(RELEASE_TIME_LINE,),
    summary="A model states a value its SBOM property cannot hold: a release "
    "time (a Hugging Face revision's, or a library caller's "
    "AiModelMetadata.release_time) that is not an ISO 8601 time. The line "
    "does not print the value.",
    did="Left the property out (no releaseTime); the rest of the model is "
    "recorded. FORMAT=unknown names a library caller's model of no format.",
    effect="thinner",
    actor="user",
    advice="Tell the user which model's release time was left out. A library "
    "caller may pass an ISO 8601 time (2024-01-31T12:00:00Z) and generate "
    "again; a value read from a model or the Hub is the source's. Do not edit "
    "the source for them.",
    subject_key="FILE",
    since="0.25.0",
)

MODEL_FIELD_INVALID_OWN_BASE: Final = Message(
    code="model-field-invalid/own-base",
    condition="invalid",
    lines=(
        Line(
            level="WARNING",
            template="FORMAT=%(format)s FILE=%(file)s: base model is the model "
            "itself; no descendantOf relationship",
        ),
    ),
    summary="A model names itself as its base model: the base model's name "
    "(a repository id, or the id a Hugging Face URL names) is the model's own "
    "name. The match is by name alone.",
    did="Added no descendantOf relationship and no second package of that "
    "name; the rest of the model is recorded.",
    effect="thinner",
    actor="user",
    advice="Tell the user which model has no base model in the SBOM, and "
    "why: its stated base model has the model's own name. A model is not its "
    "own base; a different model of the same name (a library caller's, a "
    "local file's) is matched too. Do not edit the model card or the source "
    "for them.",
    subject_key="FILE",
    since="0.25.2",
)

_NOT_HUB: Final = "; named as stated, not as a Hugging Face model, no locator"
#: A Hub URL whose path holds a ``.`` or ``..`` part.
BASE_DOT_PATH_LINE: Final = Line(
    level="WARNING",
    template="FORMAT=%(format)s FILE=%(file)s: base model %(base)s has a . or "
    ".. path part" + _NOT_HUB,
)
#: A Hub model at a revision that holds a ``.`` or ``..`` part.
BASE_DOT_REVISION_LINE: Final = Line(
    level="WARNING",
    template="FORMAT=%(format)s FILE=%(file)s: base model %(base)s has a . or "
    ".. revision part" + _NOT_HUB,
)
MODEL_FIELD_INVALID_BASE_DOT_SEGMENT: Final = Message(
    code="model-field-invalid/base-dot-segment",
    condition="invalid",
    lines=(BASE_DOT_PATH_LINE, BASE_DOT_REVISION_LINE),
    summary="A model states a base model that would be a Hugging Face id at "
    "a revision or a Hub URL but for a . or .. part of its path or revision "
    "(raw or percent-encoded): a client collapses it, so the page it "
    "reaches is not the model its parts name.",
    did="Named the base model's package by the text as stated (a URL "
    "without its credentials), with no locator, and drew its descendantOf; "
    "the Model Provenance Kit does not compare with it.",
    effect="weaker",
    actor="user",
    advice="Tell the user which base model was not read as a Hugging Face "
    "model, and why. The model card or file is the source's. Do not edit "
    "it for them.",
    subject_key="FILE",
    since="0.26.0",
)

ENTRIES: Final = (
    MODEL_FIELD_UNREADABLE,
    MODEL_FIELD_CONFLICT,
    MODEL_FIELD_CONFLICT_CARD_BASE_MODELS,
    MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
    FIELD_NOT_RECORDABLE,
    FIELD_NOT_RECORDABLE_FRAGMENT,
    FIELD_NOT_RECORDABLE_FRAGMENT_BASE,
    MODEL_FIELD_INVALID,
    MODEL_FIELD_INVALID_OWN_BASE,
    MODEL_FIELD_INVALID_BASE_DOT_SEGMENT,
)
