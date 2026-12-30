# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The variant a notice above a whole GNU licence text states.

The texts of the GPL, LGPL and AGPL leave open whether a later version may be
used; the author says it in a notice (``either version 2 of the License, or (at
your option) any later version``), which a licence file may hold above the text.
:func:`variant_above` reads it there only: the text itself holds such a notice as
an example of how to apply it.

See also: :mod:`pitloom.extract._license_statement` (the reading that asks) and
:mod:`pitloom.extract._license_variant` (the forms of an id).
"""

from __future__ import annotations

import re
from typing import Final

from pitloom.extract._license_variant import variant_candidates

__all__ = ["variant_above"]

#: The title of a text: its name, version and date (``Version 3, 29 June 2007``).
_TITLE: Final = re.compile(
    r"\bgnu\s+(?:(?:lesser|library|affero)\s+)?general\s+public\s+license\W+"
    r"version\s+\d[\d.]*,?\s+(?:\d{1,2}\s+)?[a-z]{3,9}\s+(?:19|20)\d\d\b",
    re.IGNORECASE,
)
#: An id of the family, its variant left open.
_BARE_ID: Final = re.compile(r"([AL]?)GPL-(\d+(?:\.\d+)?)")
#: What ends a sentence: a full stop before white space, or an empty line, of a
#: comment perhaps.
_SENTENCE_END: Final = re.compile(r"[.!?](?=\s|$)|\n[^\w\n]*\n")
_WORD: Final = re.compile(r"[a-z]+|\d+(?:\.\d+)*\+?")
#: A name of a licence of the family, in words.
_NAME: Final = re.compile(
    r"\b(?:(lesser|library|affero) )?(?:general public licen[cs]e|([al]?)gplv?)\b"
)
_KINDS: Final = {"lesser": "L", "library": "L", "affero": "A", "l": "L", "a": "A"}
#: A version and what is said of it, in words.
_SAID: Final = re.compile(
    r"\b(\d+(?:\.\d+)*)(?:"
    r"(?P<later>\+|(?: of (?:the|this) (?:licen[cs]e|(?:gnu )?[al]?gpl))? (?:or|and)"
    r"(?: at your (?:own )?option)?(?: an?y?)? (?:later|newer|higher|above)\b)"
    r"|(?: of (?:the|this) (?:licen[cs]e|(?:gnu )?[al]?gpl))? only"
    r"(?= as published| see|$))"
)
#: A sentence with one of these is of a part, or says what is not so.
_PARTLY: Final = re.compile(
    r"\b(?:not|no|neither|nor|never|except|unless|otherwise|some|parts|portions"
    r"|files)\b"
)


def _number(version: str) -> str:
    """*version* as an id has it: ``2`` is ``2.0``."""
    return version if "." in version else f"{version}.0"


def _stated(sentence: str, kind: str, version: str) -> str | None:
    """The variant (``-only``, ``-or-later``) *sentence* states of the licence
    of *kind* (``L``, ``A``, none) and *version*; ``""`` when it states none, and
    ``None`` when it states one of another licence, of a part, or several."""
    words = " ".join(_WORD.findall(sentence.lower()))
    said = {
        (_number(found[1]), "-or-later" if found["later"] else "-only")
        for found in _SAID.finditer(words)
    }
    names = {_KINDS.get(a or b, "") for a, b in _NAME.findall(words)}
    if not said or not names:
        return ""
    ((number, variant), *more) = said
    if more or names != {kind} or number != version or _PARTLY.search(words):
        return None
    return variant


def variant_above(text: str, licence_id: str) -> str | None:
    """The id of the variant that a notice above the licence text in *text*
    states for *licence_id*, the bare id of that text (``GPL-2.0``): the ``-only``
    or the ``-or-later`` one. ``None`` when it is no GPL, LGPL or AGPL, no title of
    its text is found, or the notices above state no variant, two, or one of
    another licence or of a part of the work."""
    bare = _BARE_ID.fullmatch(licence_id)
    title = _TITLE.search(text) if bare is not None else None
    if bare is None or title is None:
        return None
    variants: set[str] = set()
    for sentence in _SENTENCE_END.split(text[: title.start()]):
        variant = _stated(sentence, bare[1], bare[2])
        if variant is None:
            return None
        variants.add(variant)
    variants.discard("")
    if len(variants) != 1:
        return None
    stated = licence_id + variants.pop()
    known = variant_candidates(licence_id).get(licence_id, ())
    return stated if stated in known else None
