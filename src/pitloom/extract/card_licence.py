# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences a model card's YAML ``license`` states, for a card on the
Hugging Face Hub and one beside a local model alike.

A text, or a list of one, is one licence. Each text of a longer list is a
licence of its own (:mod:`pitloom.core.licence_list`), once whatever its
letter case; a value that names none (``other``, ``unknown``) is left out
beside one that does, with an ``INFO:``
(``metadata-no-effect/no-license-named``), but for an ``other`` that the card's
``license_name`` names: that name, with its ``license_link``, is the licence
(:func:`~pitloom.extract.dataset.licence.named_licence`, as for a dataset card).
An ``other`` beside no licence stays as it is. A number, true/false or a mapping
is no licence, and is said (``card-malformed``).

See also: :mod:`pitloom.extract.dataset.licence` (a dataset card).
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from typing import Final, NamedTuple

from pitloom.core.dataset_metadata import FurtherLicences
from pitloom.core.licence_list import read_list
from pitloom.core.repeated_objects import each_once
from pitloom.core.untrusted_text import escape_lone_surrogates_in
from pitloom.extract._license_classify import (
    classify_license,
    is_vague_license_value,
    is_weak_licence,
)
from pitloom.extract._license_value_names import names_no_licence_value
from pitloom.extract.dataset.licence import (
    LICENSE_LINK_FIELD,
    LICENSE_NAME_FIELD,
    named_licence,
)
from pitloom.extract.dataset.values import text_of
from pitloom.logging_config import once_path
from pitloom.messages import emit
from pitloom.messages.metadata_no_effect import METADATA_NO_EFFECT_NO_LICENSE_NAMED
from pitloom.messages.text import (
    CARD_LICENSE_ITEMS_LINE,
    CARD_LICENSE_NAME_LINE,
    CARD_LICENSE_SHAPE_LINE,
    CARD_MALFORMED,
)

__all__ = [
    "CARD_LICENSE_LISTER",
    "CARD_LICENSE_POINTER",
    "CardLicences",
    "LICENSE_NAME_POINTER",
    "OtherLicence",
    "card_licences",
]

log: Final = logging.getLogger(__name__)

#: Where the front matter of a card states the licence: a JSON Pointer.
CARD_LICENSE_POINTER: Final = "#/license"
#: Where it names the licence of an ``other``.
LICENSE_NAME_POINTER: Final = f"#/{LICENSE_NAME_FIELD}"
_KIND: Final = "huggingface-model-card"
#: The card, as the comment of a package with several licences names it.
CARD_LICENSE_LISTER: Final = "model card"
#: The value that defers to ``license_name`` and ``license_link``.
_OTHER: Final = "other"


class OtherLicence(NamedTuple):
    """The licence that ``license_name`` states for an ``other``."""

    #: The name, with its link where the card gives one that is no licence.
    text: str
    #: The name alone.
    name: str
    #: The JSON Pointer of each key it is read from.
    pointers: tuple[str, ...]


class CardLicences(NamedTuple):
    """What a card's ``license`` states: its texts as an SBOM can hold them,
    a lone surrogate written as text."""

    #: Each licence it names, in its order; ``NOASSERTION`` when it states
    #: that alone.
    texts: tuple[str, ...] = ()
    #: The value that names none, as written: ``unknown``, which says that
    #: the licence is not known, else the first (``other``). Beside
    #: :attr:`texts`, every one that was left out, joined by a comma.
    vague: str | None = None
    #: The one of :attr:`texts` that ``license_name`` states.
    other: OtherLicence | None = None
    #: Whether a text of the card held a lone surrogate, for the warning.
    lone: bool = False

    @property
    def stated(self) -> tuple[tuple[str, str | tuple[str, ...]], ...]:
        """Each of :attr:`texts` with where the card states it."""
        other = self.other
        return tuple(
            (
                text,
                other.pointers
                if other and text == other.text
                else CARD_LICENSE_POINTER,
            )
            for text in self.texts
        )

    @property
    def further(self) -> FurtherLicences | None:
        """The licences after the first."""
        if not self.texts[1:]:
            return None
        return FurtherLicences(self.texts[1:], CARD_LICENSE_LISTER)


def _texts(value: object, card: str) -> list[str]:
    """The texts of *value*, what is no text left out and said."""
    if not isinstance(value, list) or len(value) < 2:
        text, holds_text = text_of(value)
        if not holds_text:
            emit(
                log,
                CARD_MALFORMED,
                logging.WARNING,
                line=CARD_LICENSE_SHAPE_LINE,
                once=f"card-license-shape:{once_path(card)}",
                file=card,
            )
        return [] if text is None else [text]
    # YAML aliases can repeat one object past any size: each is read once.
    items = [item for item in each_once(value) if item is not None]
    read = [(None, False) if isinstance(i, list) else text_of(i) for i in items]
    refused = sum(not holds_text for _, holds_text in read)
    if refused:
        emit(
            log,
            CARD_MALFORMED,
            logging.WARNING,
            line=CARD_LICENSE_ITEMS_LINE,
            once=f"card-license-items:{once_path(card)}",
            file=card,
            number=refused,
        )
    return [text for text, _ in read if text is not None]


def _licence_of(text: str) -> str:
    """The licence *text* is read as, else *text*, whatever its letter case:
    two spellings of one licence are one."""
    read = classify_license(text, warn=False)
    return (text if read is None else read.value).lower()


def _key_text(frontmatter: Mapping[str, object], key: str, card: str) -> str | None:
    """The text of the *key* of the *frontmatter*; one of another shape is
    said."""
    text, holds_text = text_of(frontmatter.get(key))
    if not holds_text:
        emit(
            log,
            CARD_MALFORMED,
            logging.WARNING,
            line=CARD_LICENSE_NAME_LINE,
            once=f"card-{key}-shape:{once_path(card)}",
            file=card,
            field=key,
        )
    return text


def _other_licence(frontmatter: Mapping[str, object], card: str) -> OtherLicence | None:
    """The licence that ``license_name`` states for an ``other``; ``None``
    when it names none (a ``license_link`` alone is no name)."""
    name = _key_text(frontmatter, LICENSE_NAME_FIELD, card)
    if name is None or names_no_licence_value(name):
        return None
    link = _key_text(frontmatter, LICENSE_LINK_FIELD, card)
    text, fields = named_licence(name, link)
    pointers = CARD_LICENSE_POINTER, *(f"#/{field}" for field in fields)
    return OtherLicence(text, name, pointers)


def _key_of_other(other: OtherLicence) -> str:
    """What *other* is one licence by: its name, but with its link where the
    name is an SPDX licence, which the link then contradicts."""
    read = classify_license(other.name, warn=False)
    is_expression = read is not None and read.kind == "expression"
    return _licence_of(other.text if is_expression else other.name)


def _by_licence(stated: Sequence[str], other: OtherLicence | None) -> dict[str, str]:
    """The licences that *stated*, the texts of a card's list, names, each
    once, by what it reads as; *other* in the place of the first ``other``,
    but as the list spells it where the list states that licence itself, and
    with its link where the list states its name."""
    named: dict[str, str] = {}
    of_other = _key_of_other(other) if other else ""
    linked = other is not None and other.text != other.name
    for text in stated:
        if other and text.lower() == _OTHER:
            if linked or of_other not in named:
                named[of_other] = other.text
        elif not (is_vague_license_value(text) or is_weak_licence(text)):
            key = _licence_of(text)
            if other and not linked and named.get(key) == other.text:
                named[key] = text
            named.setdefault(key, text)
    return named


def card_licences(frontmatter: Mapping[str, object], card: str) -> CardLicences:
    """What ``license``, with ``license_name`` and ``license_link``, of the
    *frontmatter* of the model card *card* (its path or address, for a
    warning) states."""
    left: list[str] = []
    vague = weak = None
    # Before any two are compared: two texts can be equal once escaped.
    stated, lone = escape_lone_surrogates_in(_texts(frontmatter.get("license"), card))
    for text in stated:
        if is_vague_license_value(text):
            left.append(text)
            if vague is None or text.lower() == "unknown":
                vague = text
        elif is_weak_licence(text):
            left.append(text)
            weak = weak or text
    has_other = any(text.lower() == _OTHER for text in left)
    other, lone_other = escape_lone_surrogates_in(
        _other_licence(frontmatter, card) if has_other else None
    )
    if other is None and len(left) == len(stated):
        return CardLicences(() if weak is None else (weak,), vague)
    lone = lone or lone_other
    if other:
        left = [text for text in left if text.lower() != _OTHER]
    texts = read_list(_KIND, _by_licence(stated, other).values()).statements
    if other and (other.text not in texts or other.text in stated):
        other = None  # the list states that licence itself
    if not left:
        return CardLicences(texts, other=other, lone=lone)
    left_out = ", ".join(dict.fromkeys(left))
    emit(
        log,
        METADATA_NO_EFFECT_NO_LICENSE_NAMED,
        logging.INFO,
        once=f"card-license-left-out:{once_path(card)}:{left_out}",
        file=card,
        field="license",
        license=left_out,
        expression=", ".join(texts),
    )
    return CardLicences(texts, left_out, other, lone)
