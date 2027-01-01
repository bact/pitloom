# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""``card-malformed``: a model or dataset card whose YAML frontmatter does
not parse, or a model card's ``base_model`` of a shape no reader takes. A
card that has no frontmatter, or one that is valid YAML but no mapping, is
not malformed: it states nothing, quietly.

See also: :mod:`pitloom.enrich.readme` (the one reader of a card) and
:data:`pitloom.messages._field_tables.CARD_KINDS` (the kinds of card).
"""

from __future__ import annotations

from typing import Final

from pitloom.messages._types import ASK_FIRST, Line, Message

#: A card whose frontmatter the YAML parser refused.
CARD_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(card)s frontmatter is not valid YAML; %(failure)s",
)

#: A card whose frontmatter is over a limit of the parser (nesting, the digits
#: of an integer): maybe valid YAML.
CARD_LIMIT_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(card)s frontmatter not parsed; %(failure)s",
    since="0.26.0",
)

#: A card in an encoding of two or four bytes a character.
CARD_ENCODING_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(card)s is not UTF-8 text; not read",
    since="0.26.1",
)
#: A card whose content Git LFS holds.
CARD_POINTER_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: %(card)s is a Git LFS pointer; not read",
    since="0.26.1",
)

#: A model card's ``base_model`` (beside a local model or on the Hub) that is
#: neither a text nor a list.
CARD_BASE_SHAPE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model card base_model is neither a text nor a "
    "list; no base model read from it",
    since="0.26.0",
)
#: A model card's ``base_model_relation`` (beside a local model or on the
#: Hub) that is no text.
CARD_RELATION_SHAPE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model card base_model_relation is not a text; "
    "no relation read from it",
    since="0.26.0",
)
#: A model card's ``base_model`` list (beside a local model or on the Hub)
#: holding items that are no text.
CARD_BASE_ITEMS_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model card base_model lists %(number)s item(s) "
    "that are no text; left out",
    since="0.26.0",
)

#: A model card's ``license`` (beside a local model or on the Hub) that is no
#: text.
CARD_LICENSE_SHAPE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model card license is not a text; no license read from it",
    since="0.26.0",
)
#: A model card's ``license`` list (beside a local model or on the Hub)
#: holding items that are no text.
CARD_LICENSE_ITEMS_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model card license lists %(number)s item(s) "
    "that are no text; left out",
    since="0.26.0",
)
#: A model card's ``license_name`` or ``license_link``, read for an ``other``
#: of its ``license`` list, that is no text.
CARD_LICENSE_NAME_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model card %(field)s is not a text; not read",
    since="0.26.1",
)

#: The ``tags`` of a Hugging Face model's card that is neither a text nor a
#: list.
CARD_TAGS_SHAPE_LINE: Final = Line(
    level="WARNING",
    template="FILE=%(file)s: model card tags is neither a text nor a list; "
    "no tag read from it",
    since="0.26.0",
)

CARD_MALFORMED: Final = Message(
    code="card-malformed",
    condition="malformed",
    lines=(
        CARD_LINE,
        CARD_LIMIT_LINE,
        CARD_ENCODING_LINE,
        CARD_POINTER_LINE,
        CARD_BASE_SHAPE_LINE,
        CARD_BASE_ITEMS_LINE,
        CARD_RELATION_SHAPE_LINE,
        CARD_LICENSE_SHAPE_LINE,
        CARD_LICENSE_ITEMS_LINE,
        CARD_LICENSE_NAME_LINE,
        CARD_TAGS_SHAPE_LINE,
    ),
    summary="The YAML frontmatter at the top of a card (the block between "
    "two --- lines) does not parse: a model card beside a local model, a "
    "dataset's own card, a Hugging Face model's card, or a Hugging Face "
    "dataset card a Hub model lists. "
    "The line gives what the parser reported. Or the card is no UTF-8 text "
    "(UTF-16), or a Git LFS pointer. Or a model card (beside a "
    "local model, or a Hugging Face model's) states base_model in a shape "
    "no reader takes: a mapping, a number or true/false, or a list holding "
    "such items (or null); or a base_model_relation that is no text; or a "
    "license that is no text (a number, true/false or a mapping), or a list "
    "holding such items (a datasets that is no text: "
    "dataset-field-invalid), or a license_name or license_link that is no "
    "text, beside a license list with other in it; or, a Hugging Face "
    "model's, a tags that is a number, a date or true/false. "
    "Each line is said once per card.",
    did="Used nothing of the frontmatter and went on: a model card beside a "
    "local model sets no license or datasets; a Hugging Face model card "
    "also no tags, base_model, library_name, language, pipeline_tag or "
    "model-index; a dataset card no license, license_name, license_link, "
    "version, tags or pretty_name; a Hugging Face dataset card no license or "
    "keywords (the description is still read from the text of a card that is "
    "UTF-8 text and no pointer). Of a "
    "base_model of another shape, read no base model from it; of a list, "
    "left out each item that is no text and read the rest; of a "
    "base_model_relation that is no text, read no relation; of a license "
    "that is no text, read no license from the card (the licence files of a "
    "Hugging Face repository are still looked at); of a list, declared each "
    "text and left out the rest; of a license_name that is no text, left "
    "out the other it names, and of a license_link, declared the name "
    "alone; of a tags of another shape, read "
    "nothing from it. A model's card, or a Hugging Face dataset's, "
    "whose frontmatter does not parse is a source outcome of it in the SBOM "
    "(Outcome failed, Reason source-malformed; format-unsupported for one in "
    "UTF-16; Outcome refused, Reason lfs-pointer for a pointer).",
    effect="thinner",
    actor="user",
    advice="Tell the user which card's frontmatter is not valid YAML and what "
    "the parser reported, or which card's base_model, base_model_relation, "
    "license, license_name, license_link or tags was not read whole, as the "
    "line says. They fix the card and generate again: one that is not UTF-8 text "
    "is saved as UTF-8, one that is a Git LFS pointer is fetched with git lfs "
    "pull; a Hugging Face "
    "dataset card only its maintainers can fix. Do not edit the card for them; "
    f"{ASK_FIRST}",
    subject_key="FILE",
    since="0.23.0",
)

ENTRIES: Final = (CARD_MALFORMED,)
