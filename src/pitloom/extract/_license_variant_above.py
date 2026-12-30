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

All that stands above has to be known: a name with its version, copyright lines, a
notice of a known form (:data:`_NOTICE`), the paragraphs written with it
(:data:`_BESIDE`). With any other sentence nothing is read, as it may limit the
notice (``when built with x``), make it an example, or tell of another work.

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
#: What ends a sentence: a ``.``, ``!`` or ``?`` before white space, an empty line, of a
#: comment perhaps, or the line before a ``License URI:``.
_SENTENCE_END: Final = re.compile(
    r"[.!?](?=\s|$)|\n[^\w\n]*\n|\n(?=\W*licen[cs]e ur[il]\b)", re.IGNORECASE
)
_WORD: Final = re.compile(r"[a-z]+|\d+(?:\.\d+)*\+?")

_GNU: Final = r"(?:lesser |library |affero )?general public licen[cs]e|[al]?gplv?"
_KIND: Final = re.compile(
    r"\b(?:(lesser|library|affero) )?general public licen|\b([al]?)gpl"
)
_KINDS: Final = {"lesser": "L", "library": "L", "affero": "A", "l": "L", "a": "A"}
_NAMED: Final = rf"(?:the )?(?:gnu )?(?:{_GNU})(?: [al]?gplv?)?"
_NUMBER: Final = r"\d+(?:\.\d+)?"
_SAID: Final = (
    rf"(?:either )?(?:version |v )?(?P<number>{_NUMBER})(?:"
    r"(?P<later>(?:\+|(?: of the licen[cs]e)? or(?: at your option)?(?: any| a)?"
    r" (?:later|newer|higher)(?: versions?)?(?: at your option)?)"
    r"(?: [al]?gplv? (?P=number)\+)?)"
    r"|(?: of the licen[cs]e)? only)"
)
_PUBLISHED: Final = r" as published by the (?:free software foundation|fsf)"
#: The package, as its notice calls it: never by a name, which may be of a part.
_THIS: Final = (
    r"this (?:program|library|software|package|project|work|code|product"
    r"|application|tool|plugin|driver|extension)"
)
#: The package in a paragraph that states no licence, by a name perhaps.
_WORK: Final = rf"(?:{_THIS}|[a-z]+)"
#: A notice in words, whole.
_NOTICE: Final = re.compile(
    rf"(?:{_THIS} is |licen[cs]e(?: type)? )?(?:"
    r"free software you (?:can|may) redistribute it and or modify it under |"
    r"(?:free software )?(?:(?:licen[cs]ed|released|distributed|available"
    r"|made available) )?(?:under )?"
    rf")(?:(?:the )?terms of )?{_NAMED}(?:{_PUBLISHED})? {_SAID}(?:{_PUBLISHED})?"
)
#: The page of a licence at ``gnu.org`` or ``fsf.org``.
_URL: Final = (
    r"https? (?:www )?(?:gnu|fsf) org(?: (?:old|licen[cs]es|[al]?gpl"
    rf"|{_NUMBER}|en|html|txt))*"
)
#: The words of the addresses the Free Software Foundation has had.
_ADDRESS: Final = (
    r"(?:inc|franklin|temple|milk|mass|street|st|place|pl|ave|avenue|suite|ste"
    r"|fifth|5|th|floor|fl|cambridge|boston|ma|us|usa|\d{2,6})"
)
#: A sentence written with a notice, whole: no warranty, where the text is.
_BESIDE: Final = re.compile(
    rf"{_WORK} is distributed in the hope that it will be useful but without any "
    r"warranty(?: without even the implied warranty of merchantability"
    r"(?: or fitness for a particular purpose)?)?"
    rf"|see {_NAMED} for more details"
    rf"|you should have received a copy of {_NAMED}(?: version {_NUMBER})?"
    rf"(?: along with {_WORK})?(?: (?:if not )?see {_URL}"
    rf"| if not write to the free software foundation(?: {_ADDRESS})*)?"
    rf"|if not (?:see {_URL}|write to the free software foundation(?: {_ADDRESS})*)"
    rf"|{_ADDRESS}(?: {_ADDRESS})*"
    rf"|(?:licen[cs]e ur[il] |(?:for (?:further|more) information )?see )?{_URL}"
    r"|(?:for reference )?(?:(?:a|the) (?:full |complete )?(?:copy|text) of )?"
    rf"{_NAMED}(?: (?:version |v )?{_NUMBER})? (?:is |are )?"
    r"(?:(?:included|reproduced|given|provided) )?(?:below|here|follows)"
    r"|all rights reserved"
)
#: The copyright line of the Free Software Foundation, no plain notice line by
#: its words.
_FSF_COPYRIGHT: Final = re.compile(
    r"copyright (?:c )?[\d ]+free software foundation(?: inc)?"
)
#: A heading: one name and a version with a dot (``Demo version 1.3``), not one
#: that tells since or until when.
_HEADING: Final = re.compile(
    r"(?!(?:since|from|after|before|until|till|to|for|in|as|with|by|upto) )"
    r"[a-z][a-z0-9]* (?:version |v )?\d+(?:\.\d+)+"
)
#: Signs that strike a notice out, or leave it to be chosen (``- [ ] GPLv2+``), and
#: letters no form has.
_NOT_READ: Final = re.compile(r"[~!\[\]]|[^\W\d_a-zA-Z]")


def _words(text: str) -> str:
    return " ".join(_WORD.findall(text.lower()))


def _without_heading(text: str) -> str:
    """*text* without its copyright lines and the heading it starts with
    (:data:`_HEADING`)."""
    lines = [
        line
        for line in without_copyright_lines(text).splitlines()
        if _FSF_COPYRIGHT.fullmatch(_words(line)) is None
    ]
    first = next((at for at, line in enumerate(lines) if _words(line)), 0)
    if lines and _HEADING.fullmatch(_words(lines[first])) is not None:
        del lines[first]
    return "\n".join(lines)


def _stated(words: str, kind: str, version: str) -> str | None:
    """The variant (``-only``, ``-or-later``) that the notice *words* states of
    the licence of *kind* (``L``, ``A``, none) and *version*; ``None`` when it is
    no notice, or one of another licence or of a part."""
    notice = _NOTICE.fullmatch(words)
    if notice is None:
        return None
    number = notice["number"]
    kinds = {_KINDS.get(a or b, "") for a, b in _KIND.findall(words)}
    if kinds != {kind} or version != (number if "." in number else f"{number}.0"):
        return None
    return "-or-later" if notice["later"] else "-only"


def variant_above(text: str, licence_id: str) -> str | None:
    """The id of the variant that a notice above the licence text in *text*
    states for *licence_id*, the bare id of that text (``GPL-2.0``): the ``-only``
    or the ``-or-later`` one. ``None`` when it is no GPL, LGPL or AGPL, no one
    title of its text is found, or what stands above is not all known or states no
    variant, two, or one of another licence."""
    bare = _BARE_ID.fullmatch(licence_id)
    titles = list(_TITLE.finditer(text)) if bare is not None else []
    if bare is None or len(titles) != 1:
        return None
    above = _without_heading(text[: titles[0].start()])
    if _NOT_READ.search(above):
        return None
    variants: set[str] = set()
    for sentence in _SENTENCE_END.split(above):
        words = _words(sentence)
        if not words or _BESIDE.fullmatch(words):
            continue
        variant = _stated(words, bare[1], bare[2])
        if variant is None:
            return None
        variants.add(variant)
    if len(variants) != 1:
        return None
    stated = licence_id + variants.pop()
    known = variant_candidates(licence_id).get(licence_id, ())
    return stated if stated in known else None
