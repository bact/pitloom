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
(``metadata-no-effect/no-license-named``). A number, true/false or a mapping
is no licence, and is said (``card-malformed``).

See also: :mod:`pitloom.extract.dataset.licence` (a dataset card).
"""

from __future__ import annotations

import logging
from typing import Final, NamedTuple

from pitloom.core.dataset_metadata import FurtherLicences
from pitloom.core.licence_list import read_list
from pitloom.core.repeated_objects import each_once
from pitloom.extract._license_classify import (
    classify_license,
    is_vague_license_value,
    is_weak_licence,
)
from pitloom.extract.dataset.values import text_of
from pitloom.logging_config import once_path
from pitloom.messages import emit
from pitloom.messages.metadata_no_effect import METADATA_NO_EFFECT_NO_LICENSE_NAMED
from pitloom.messages.text import (
    CARD_LICENSE_ITEMS_LINE,
    CARD_LICENSE_SHAPE_LINE,
    CARD_MALFORMED,
)

__all__ = [
    "CARD_LICENSE_LISTER",
    "CARD_LICENSE_POINTER",
    "CardLicences",
    "card_licences",
]

log: Final = logging.getLogger(__name__)

#: Where the front matter of a card states the licence: a JSON Pointer.
CARD_LICENSE_POINTER: Final = "#/license"
_KIND: Final = "huggingface-model-card"
#: The card, as the comment of a package with several licences names it.
CARD_LICENSE_LISTER: Final = "model card"


class CardLicences(NamedTuple):
    """What a card's ``license`` states."""

    #: Each licence it names, in its order; ``NOASSERTION`` when it states
    #: that alone.
    texts: tuple[str, ...] = ()
    #: The value that names none, as written: ``unknown``, which says that
    #: the licence is not known, else the first (``other``). Beside
    #: :attr:`texts`, every one that was left out, joined by a comma.
    vague: str | None = None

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


def card_licences(value: object, card: str) -> CardLicences:
    """What *value*, the ``license`` of the model card *card* (its path or
    address, for a warning), states."""
    named: dict[str, str] = {}
    left: list[str] = []
    vague = weak = None
    for text in _texts(value, card):
        if is_vague_license_value(text) or is_weak_licence(text):
            left.append(text)
        if is_vague_license_value(text):
            if vague is None or text.lower() == "unknown":
                vague = text
        elif is_weak_licence(text):
            weak = weak or text
        else:
            named.setdefault(_licence_of(text), text)
    if not named and weak is not None:
        return CardLicences((weak,), vague)
    texts = read_list(_KIND, named.values()).statements
    if not (texts and left):
        return CardLicences(texts, vague)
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
    return CardLicences(texts, left_out)
