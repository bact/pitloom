# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What is said of a model's base models and how it was derived from
them: two spellings of one base model
(``model-field-conflict/base-model-spelling``), one of no page joined to
one of several pages by sort order (``/base-model-tie``), a card's local
path kept apart from a GGUF file's entries (``/base-model-path``); a
Hugging Face Hub relation tag naming no base model the model states
(``/base-relation-tag``); tags naming one with two relations
(``/base-relation-tags``); a stated base model or relation that is a
placeholder or ``none`` (``model-field-invalid/base-placeholder``); a
conflict record of them that breaks its rules (``/base-model-record``).

See also: :mod:`pitloom.messages._model_field` (the family's other
entries), :mod:`pitloom.messages._model_field_fragment` (what an
enrichment fragment cannot change) and
:mod:`pitloom.assemble.spdx3._ai_base_model` (the lineage that says it).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import Line, Message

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
#: One statement naming several base models whose locator none of them
#: takes: another statement naming them states another one, which they
#: take.
BASE_MODEL_SHARED_UNKEPT_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: base model %(base)s (from "
    "%(base_source)s) names each of %(kept_bases)s; no package of its own, "
    "and its locator is on none: they take the one of %(kept_base)s",
)
MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING: Final = Message(
    code="model-field-conflict/base-model-spelling",
    condition="conflict",
    lines=(
        BASE_MODEL_SPELLING_LINE,
        BASE_MODEL_MASKED_SPELLING_LINE,
        BASE_MODEL_SHARED_LINE,
        BASE_MODEL_SHARED_UNKEPT_LINE,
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
    "names each, with the version and organisation stated of it. Each of "
    "them that states no locator takes the one such a statement states; of "
    "several statements stating different ones, that of the one naming a "
    "package best (a Hub id first). The line of each other one says its "
    "locator is on none and names, at its locator, the one taken.",
    effect="none",
    actor="none",
    advice="Nothing to do: the spellings name one base model, recorded "
    "once, and a statement naming several adds no package; each statement "
    "keeps its own claim.",
    subject_key="FILE",
    since="0.26.0",
)

#: One statement stating no page that names several base models of
#: different pages (display names stating a url), joined to one by sort
#: order.
BASE_MODEL_TIE_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: base model %(base)s (from "
    "%(base_source)s) names each of %(kept_bases)s; joined to %(kept_base)s, "
    "the first by sort order",
)
MODEL_FIELD_CONFLICT_BASE_MODEL_TIE: Final = Message(
    code="model-field-conflict/base-model-tie",
    condition="conflict",
    lines=(BASE_MODEL_TIE_LINE,),
    summary="A model states a base model with no page (a GGUF display name "
    "stating no url) beside several of its name that state different pages "
    "(display names, each with its url): nothing it states tells which one "
    "it is. Said once per text and model.",
    did="Joined it to the first of them by sort order (its package, "
    "descendantOf and claim are that one's), whatever the order stated; "
    "the others are base models of their own. The line names each, at its "
    "page, and the one joined.",
    effect="none",
    actor="none",
    advice="Nothing to do: nothing stated tells which base model of its "
    "name it is, so it is drawn as the first by sort order, not by a "
    "source; the line names each, at its page, and the one joined.",
    subject_key="FILE",
    since="0.26.0",
)

#: A card's local path no GGUF display name beside it was written from.
BASE_MODEL_PATH_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: base model %(base)s (from "
    "%(base_source)s) is a local path; no GGUF entry is the one gguf-py "
    "writes from it, so a base model of its own",
)
#: A card's local path whose GGUF entry gguf-py also writes from another
#: of the card's texts.
BASE_MODEL_PATH_SHARED_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: base model %(base)s (from "
    "%(base_source)s) is a local path; gguf-py writes its GGUF entry from "
    "%(kept_base)s too, so a base model of its own",
)
#: A card's local path gguf-py writes several GGUF entries' text from
#: (two releases): none of them is its one entry.
BASE_MODEL_PATH_SEVERAL_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: base model %(base)s (from "
    "%(base_source)s) is a local path; %(number)s GGUF entries are the one "
    "gguf-py writes from it, so a base model of its own",
)
MODEL_FIELD_CONFLICT_BASE_MODEL_PATH: Final = Message(
    code="model-field-conflict/base-model-path",
    condition="conflict",
    lines=(
        BASE_MODEL_PATH_LINE,
        BASE_MODEL_PATH_SHARED_LINE,
        BASE_MODEL_PATH_SEVERAL_LINE,
    ),
    summary="A model card states a local path as a base model (./m, "
    "/data/m, .\\m, C:/m, ~/m, a file: URL) beside a GGUF file's display "
    "names, and no entry is the one llama.cpp's gguf-py writes from it, "
    "several are (two releases), or gguf-py writes that entry from another "
    "of the card's texts too. Said once per text and model.",
    did="Recorded the path as stated, never resolved, as a base model of "
    "its own with its own descendantOf; the GGUF entries are drawn as they "
    "are. The line says why (no entry is the one gguf-py writes from it, "
    "the count of those that are, or another text the line names that it "
    "writes that entry from).",
    effect="none",
    actor="none",
    advice="Nothing to do: a local path names a place, not a model, so it "
    "is recorded as stated, a base model of its own beside the GGUF "
    "file's entries, none of which is the one written from it alone; the "
    "line says why.",
    subject_key="FILE",
    since="0.26.0",
)

#: A Hub relation tag names no base model the model states.
BASE_RELATION_TAG_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: %(number)s Hub relation tag(s) "
    "name no base model the model states, the first %(base)s; not linked",
)
MODEL_FIELD_CONFLICT_BASE_RELATION_TAG: Final = Message(
    code="model-field-conflict/base-relation-tag",
    condition="conflict",
    lines=(BASE_RELATION_TAG_LINE,),
    summary="A Hugging Face Hub model's base_model:<relation>:<id> tag "
    "names a base model its card does not state: in most such repositories "
    "the base model was renamed on the Hub after the card named it. Said "
    "once per model.",
    did="Linked no base model for the tag: a tag adds none of its own, and "
    "no stated base model is the one it names. The Note of the model's "
    "base_model_relation provenance can name its relation. The line counts "
    "such tags and names the first, credentials masked.",
    effect="none",
    actor="none",
    advice="Nothing to do: a base model the card states is linked, and one "
    "that only a tag names is not.",
    subject_key="FILE",
    since="0.26.0",
)

#: Hub relation tags name one base model with two relations.
BASE_RELATION_TAGS_LINE: Final = Line(
    level="INFO",
    template="FORMAT=%(format)s FILE=%(file)s: the Hub's relation tags state two "
    "relations of %(number)s base model(s), the first %(base)s; the first "
    "tag's kept: %(kept)s",
)
MODEL_FIELD_CONFLICT_BASE_RELATION_TAGS: Final = Message(
    code="model-field-conflict/base-relation-tags",
    condition="conflict",
    lines=(BASE_RELATION_TAGS_LINE,),
    summary="A Hugging Face Hub model's base_model:<relation>:<id> tags name "
    "one base model its card states (in two spellings, or one spelling "
    "twice) with two relations, and the card states no relation of its own. "
    "Said once per model.",
    did="Put the first such tag's relation, in the Hub's tag order, on the "
    "base model's relationships, and recorded every tag's relation in a "
    "conflict/2 annotation of base_model_relation. A base model that is not "
    "linked (the model itself, or one a library caller took out) has neither: "
    "the Note of the model's base_model_relation provenance entry names it and "
    "the relations. The line counts such base models and names the first, with "
    "the first tag's relation.",
    effect="none",
    actor="none",
    advice="Nothing to do: the relation kept is the Hub's first; the other is "
    "in the conflict record, or in that Note.",
    subject_key="FILE",
    since="0.26.0",
)

#: The record of a conflict of a model's base models breaks its own rules.
BASE_MODEL_RECORD_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: conflict record of %(provenance_field)s breaks its "
    "rules (%(broken_rules)s); not written",
)
MODEL_FIELD_INVALID_BASE_MODEL_RECORD: Final = Message(
    code="model-field-invalid/base-model-record",
    condition="invalid",
    lines=(BASE_MODEL_RECORD_LINE,),
    summary="The sources of a model state different base models, or relations "
    "to one, and the conflict record of them breaks a rule of a record: the "
    "claim a library caller gives as the provenance entry of its base models "
    "has no Kind (kind-missing), or does not say who states it "
    "(facet-missing), say. "
    "No statement Pitloom reads gives such a record.",
    did="Left the record out: the SBOM links the base models as it does with "
    "one, and does not say what the other source states.",
    effect="thinner",
    actor="user",
    advice="Tell the user which model has a conflict of base models the SBOM "
    "does not record, and the rules the line names. It gets its record when "
    "the claim the library caller gives is whole, or is left out: the caller "
    "is then named as the source. Do not change the model for them.",
    subject_key="FILE",
    since="0.26.0",
)

#: A placeholder stated as a base model, or a ``none`` beside a base model.
BASE_PLACEHOLDER_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: base model %(base)s names no model; left out",
)
#: ``none`` stated: there is no base model.
BASE_NONE_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: base model %(base)s states that there is none; "
    "none recorded",
)
#: A card's ``base_model_relation`` that is a placeholder or ``none``.
BASE_RELATION_PLACEHOLDER_LINE: Final = Line(
    level="INFO",
    template="FILE=%(file)s: base_model_relation %(entry)s states no relation; "
    "left out",
)
MODEL_FIELD_INVALID_BASE_PLACEHOLDER: Final = Message(
    code="model-field-invalid/base-placeholder",
    condition="invalid",
    lines=(
        BASE_PLACEHOLDER_LINE,
        BASE_NONE_LINE,
        BASE_RELATION_PLACEHOLDER_LINE,
    ),
    summary="A model card, a GGUF file or a library caller states as a base "
    "model, or a card as its base_model_relation, a word that names none: "
    "UNKNOWN, N/A or NOASSERTION (no information), or none (there is none), "
    "in any case. A repository of such a name (org/none) is a base model.",
    did="Wrote no package and no relationship for it. UNKNOWN and the like "
    "state nothing, so the next source is asked; none is the statement that "
    "there is no base model, unless the same source names one beside it.",
    effect="none",
    actor="none",
    advice="Nothing to do: the word is no base model.",
    subject_key="FILE",
    since="0.26.0",
)

ENTRIES: Final = (
    MODEL_FIELD_CONFLICT_BASE_MODEL_SPELLING,
    MODEL_FIELD_CONFLICT_BASE_MODEL_TIE,
    MODEL_FIELD_CONFLICT_BASE_MODEL_PATH,
    MODEL_FIELD_CONFLICT_BASE_RELATION_TAG,
    MODEL_FIELD_CONFLICT_BASE_RELATION_TAGS,
    MODEL_FIELD_INVALID_BASE_MODEL_RECORD,
    MODEL_FIELD_INVALID_BASE_PLACEHOLDER,
)
