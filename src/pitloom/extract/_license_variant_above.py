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

All that stands above has to be known: copyright lines, a notice of a known form
(:data:`_NOTICE`), the paragraphs written with it (:data:`_BESIDE`), in plain
signs (:data:`_PLAIN`). With any other line nothing is read, as it may limit the
notice (``when built with x``), make it an example, or tell of another work: a
name alone (``libfoo 1.3``) may be that of a part.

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
#: The same below the title, where a sentence may go on after an empty line, but
#: for the ``.`` of ``v. 2``.
_STOP: Final = re.compile(r"(?<!\bv)(?<!\bver)[.!?](?=\s|$)", re.IGNORECASE)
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
    rf"{_THIS} is distributed in the hope that it will be useful but without any "
    r"warranty(?: without even the implied warranty of merchantability"
    r"(?: or fitness for a particular purpose)?)?"
    rf"|see {_NAMED} for more details"
    rf"|you should have received a copy of {_NAMED}(?: version {_NUMBER})?"
    rf"(?: along with {_THIS})?(?: (?:if not )?see {_URL}"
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
#: A number told of a licence in words: ``version 2``, ``gplv 2``, ``gpl 2.0``.
_VERSION: Final = re.compile(rf"\b(?:version|v|[al]?gplv?|licen[cs]es?) ({_NUMBER})\b")
#: The address of a page, in the angle brackets it may be written in.
_LINK: Final = re.compile(r"<(https?://[^\s<>]{1,200})>")
#: The signs of plain text and of a comment. Any other may strike a notice out,
#: quote it, doubt it (``GPLv2+?``) or leave it to be chosen (``[ ] GPLv2+``).
_PLAIN: Final = re.compile(r"[\sA-Za-z0-9.,;:()/+*#=_-]*")
#: A box to tick: brackets with no word in them.
_EMPTY: Final = re.compile(r"\([^A-Za-z0-9()]*\)")
#: A version with ``only``, or ``no later``, at most 16 words after or before it.
_SOME: Final = r"(?:[^ ]+ ){0,16}?"
_ONLY: Final = re.compile(
    rf"{_VERSION.pattern}(?= {_SOME}(?:only\b|(?:not|no) (?:(?:any|a|or) )?"
    r"(?:later|newer|higher)\b))"
    rf"|\bonly (?={_SOME}(?:version|v|[al]?gplv?|licen[cs]es?) ({_NUMBER})\b)"
)
#: The sign of a comment that a line starts with.
_SIGN: Final = re.compile(r"^[ \t]*(?:#+|//+|/\*+|\*+/?|--+)(?=\s|$)", re.MULTILINE)


def _words(text: str) -> str:
    return " ".join(_WORD.findall(text.lower()))


def _without_copyright(text: str) -> str:
    """*text* without its copyright lines, nor the signs of a comment."""
    text = _SIGN.sub("", text.removeprefix("\ufeff"))
    return "\n".join(
        line
        for line in without_copyright_lines(text).splitlines()
        if _FSF_COPYRIGHT.fullmatch(_words(line)) is None
    )


def _kinds_of(words: str) -> set[str]:
    """The kinds of the licences *words* name (``L``, ``A``, none)."""
    return {_KINDS.get(a or b, "") for a, b in _KIND.findall(words)}


def _goes_with(words: str, kind: str, version: str) -> bool:
    """Whether *words* are a sentence written with a notice, and name no licence
    but that of *kind* and *version*, or the GPL of that version, which notices of
    the others name by mistake."""
    if _BESIDE.fullmatch(words) is None or not _kinds_of(words) <= {kind, ""}:
        return False
    return all(_full(number) == version for number in _VERSION.findall(words))


def _full(number: str) -> str:
    """*number* as an id has it: ``2.0`` for ``2``."""
    return number if "." in number else f"{number}.0"


def _is_said_only(below: str, version: str) -> bool:
    """Whether a sentence *below* the title says *version* and ``only`` near it
    (:data:`_ONLY`): no text of these licences has one."""
    return any(
        _full(after or before) == version
        for sentence in _STOP.split(below)
        for after, before in _ONLY.findall(_words(sentence))
    )


def _stated(words: str, kind: str, version: str) -> str | None:
    """The variant (``-only``, ``-or-later``) that the notice *words* states of
    the licence of *kind* (``L``, ``A``, none) and *version*; ``None`` when it is
    no notice, or one of another licence or of a part."""
    notice = _NOTICE.fullmatch(words)
    if notice is None:
        return None
    if _kinds_of(words) != {kind} or _full(notice["number"]) != version:
        return None
    return "-or-later" if notice["later"] else "-only"


def variant_above(text: str, licence_id: str) -> str | None:
    """The id of the variant that a notice above the licence text in *text*
    states for *licence_id*, the bare id of that text (``GPL-2.0``): the ``-only``
    or the ``-or-later`` one. ``None`` when it is no GPL, LGPL or AGPL, no one
    title of its text is found, or what stands above is not all known or states no
    variant, two, or one of another licence, or when ``version 2 only`` is said below
    a notice of a later version."""
    bare = _BARE_ID.fullmatch(licence_id)
    titles = list(_TITLE.finditer(text)) if bare is not None else []
    if bare is None or len(titles) != 1:
        return None
    above = _LINK.sub(r"\1", _without_copyright(text[: titles[0].start()]))
    if _PLAIN.fullmatch(above) is None or _EMPTY.search(above) is not None:
        return None
    variants: set[str] = set()
    for sentence in _SENTENCE_END.split(above):
        words = _words(sentence)
        if not words or _goes_with(words, bare[1], bare[2]):
            continue
        variant = _stated(words, bare[1], bare[2])
        if variant is None:
            return None
        variants.add(variant)
    if len(variants) != 1:
        return None
    variant = variants.pop()
    if variant == "-or-later" and _is_said_only(text[titles[0].end() :], bare[2]):
        return None
    stated = licence_id + variant
    known = variant_candidates(licence_id).get(licence_id, ())
    return stated if stated in known else None
