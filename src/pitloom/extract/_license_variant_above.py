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

A notice counts when its whole sentence is of a known form (:data:`_NOTICE`), so
no word that limits it is passed over (``or a later version at the discretion of
the author``). Any other sentence on such a licence and a version, or a word of
another work (:data:`_ANOTHER_WORK`), and nothing is read.

See also: :mod:`pitloom.extract._license_statement` (the reading that asks) and
:mod:`pitloom.extract._license_variant` (the forms of an id).
"""

from __future__ import annotations

import re
from typing import Final

from pitloom.extract._license_notice import without_copyright_lines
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

_GNU: Final = r"(?:lesser |library |affero )?general public licen[cs]e|[al]?gplv?"
_NAME: Final = re.compile(rf"\b(?:{_GNU})\b")
_KIND: Final = re.compile(r"\b(?:(lesser|library|l(?=gpl))|(affero|a(?=gpl)))")
#: A version, of a licence perhaps.
_VERSION: Final = re.compile(r"\b(?:versions?|v|[al]?gplv?) \d")
_NAMED: Final = rf"(?:the )?(?:gnu )?(?:{_GNU})(?: [al]?gplv?)?"
_SAID: Final = (
    r"(?:either )?(?:version |v )?(?P<number>\d+(?:\.\d+)?)(?:"
    r"(?P<later>\+|(?: of the licen[cs]e)? or(?: at your option)?(?: any| a)?"
    r" (?:later|newer|higher)(?: versions?)?(?: at your option)?)"
    r"|(?: of the licen[cs]e)? only)"
)
_PUBLISHED: Final = r" as published by the (?:free software foundation|fsf)"
_WORK: Final = (
    r"this (?:program|library|software|package|project|work|code|product"
    r"|application|tool|plugin|module|file|script|driver|extension) is "
)
#: A notice in words, whole: after ``this program is``, whatever stands before
#: it, or after a name of up to four words, or none.
_NOTICE: Final = re.compile(
    rf"(?:.*?\b{_WORK}|(?:[a-z]+ ){{1,4}}is |licen[cs]e(?: type)? )?(?:"
    r"free software you (?:can|may) redistribute it and or modify it under |"
    r"(?:(?:licen[cs]ed|released|distributed|available|made available) )?(?:under )?"
    rf")(?:(?:the )?terms of )?{_NAMED}(?:{_PUBLISHED})? {_SAID}(?:{_PUBLISHED})?"
)
#: Words that tell of a work, a part or a time beside the package itself, or of
#: an exception to the licence.
_ANOTHER_WORK: Final = re.compile(
    r"\b(?:third|bundl\w*|includ\w*|contain\w*|vendor\w*|incorporat\w*|embed\w*"
    r"|link(?:s|ed|ing)|bas(?:ed|es) on|deriv\w*|depend\w*|requires?|uses|using"
    r"|components?|parts|portions|files|modules|director(?:y|ies)|documentation"
    r"|docs|manual|examples|tests|tools|contributions|exceptions?|except|unless"
    r"|otherwise|some|before|previous\w*|former\w*|original\w*|was|were)\b"
)
#: What stands at the start of each text of the family.
_OF_A_TEXT: Final = "distribute verbatim copies"


def _words(text: str) -> str:
    return " ".join(_WORD.findall(text.lower()))


def _stated(words: str, kind: str, version: str) -> str | None:
    """The variant (``-only``, ``-or-later``) the sentence *words* states of the
    licence of *kind* (``L``, ``A``, none) and *version*; ``""`` when it is on no
    version of such a licence; ``None`` when it is, but is no notice or one of
    another licence."""
    if _NAME.search(words) is None:
        return ""
    notice = _NOTICE.fullmatch(words)
    if notice is None:
        return None if _VERSION.search(words) else ""
    number = notice["number"]
    kinds = {"L" if lesser else "A" for lesser, _ in _KIND.findall(words)} or {""}
    if kinds != {kind} or version != (number if "." in number else f"{number}.0"):
        return None
    return "-or-later" if notice["later"] else "-only"


def variant_above(text: str, licence_id: str) -> str | None:
    """The id of the variant that a notice above the licence text in *text*
    states for *licence_id*, the bare id of that text (``GPL-2.0``): the ``-only``
    or the ``-or-later`` one. ``None`` when it is no GPL, LGPL or AGPL, no title of
    its text is found, or what stands above states no variant, two, one of
    another licence, or may be of another work."""
    bare = _BARE_ID.fullmatch(licence_id)
    title = _TITLE.search(text) if bare is not None else None
    if bare is None or title is None:
        return None
    above = without_copyright_lines(text[: title.start()])
    words = _words(above)
    if _ANOTHER_WORK.search(words) or _OF_A_TEXT in words:
        return None
    variants: set[str] = set()
    for sentence in _SENTENCE_END.split(above):
        variant = _stated(_words(sentence), bare[1], bare[2])
        if variant is None:
            return None
        variants.add(variant)
    variants.discard("")
    if len(variants) != 1:
        return None
    stated = licence_id + variants.pop()
    known = variant_candidates(licence_id).get(licence_id, ())
    return stated if stated in known else None
