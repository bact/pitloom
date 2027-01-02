# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether words beside a licence restrict what it allows.

See also: :mod:`pitloom.extract._license_own_words` (a licence file in words of its own)
and :mod:`pitloom.extract._license_value_names` (a value that names a licence).
"""

from __future__ import annotations

import re
import unicodedata
from bisect import bisect_left, bisect_right
from collections.abc import Collection, Sequence
from itertools import accumulate
from typing import Final

from pitloom.extract._license_commons_clause import names_commons_clause
from pitloom.extract._license_html_text import plain_text
from pitloom.extract._license_notice import without_copyright_lines

__all__ = ["LIBRARY_WORDS", "is_unread_script", "restricts"]

_FOR: Final = r"(?:use|purposes?|applications?|projects?)"
_KIND: Final = r"(?:academic|educational|evaluation|internal|personal|private|research)"
_ACT: Final = (
    r"(?:copy|copied|distributed?|modify|modified|redistributed?|sell|share|sold|used?)"
)
#: Phrases that restrict what may be done, in words parted by one space. Phrases, not
#: words: ``commercial`` and ``only`` alone are in harmless texts too.
_RESTRICTING: Final = re.compile(
    r"\b(?:"
    r"(?:may|must|shall) not|not for|no sale"
    rf"|(?:do not|don t|can(?:not| not| t)(?: be)?) {_ACT}"
    r"|not (?:allowed|covered(?! by any warranty)|granted|licensed|permitted)"
    r"|prohibited|forbidden"
    r"|no(?:n ?| )commercial(?:ly)?|only for|only with|only if"
    r"|only (?:be )?used?|used? (?:only|solely)|(?<!not )(?:limited|restricted) to"
    rf"|{_FOR} only|not to be {_ACT}|commercial use (?:needs|requires)"
    rf"|{_KIND}(?: \w+){{0,3}} only|{_KIND}(?: \w+)? {_FOR}"
    r"|without (?:\w+ ){0,4}(?:agreement|approval|consent|permission)"
    r"|(?<!without )(?<!without any )(?:additional|extra|further|other|special)"
    r" (?:use )?(?:conditions|restrictions|terms)"
    r"|for (?:\w+ ){1,3}only"
    r"|resell|resale|rental|proprietary|confidential"
    r"|commercial licen[cs]e"
    # of AI models: a duty from a number of users or an income on, and to name the model
    r"|monthly active users|(?:annual|monthly|yearly) revenue"
    r"|(?:must|shall) (?:continue to identify|prominently display)"
    r")\b"
)
#: Words of the licence files of libraries that many packages bundle, which restrict
#: nothing there, each whole as the library's own file has it.
LIBRARY_WORDS: Final = (
    # FreeType, LICENSE.TXT
    "the freetype 2 font engine is copyrighted work and cannot be used legally without"
    " a software license in order to make this project usable to a vast majority of"
    " developers",
    "this license is suited to products which don t use the gnu general public license",
    "the md5 checksum support only used for debugging in development builds is in the"
    " public domain",
    # the Independent JPEG Group, README.ijg
    "you may not pretend that you wrote this software if you use it in a program you"
    " must acknowledge somewhere in your documentation that you ve used the ijg code",
    "permission for use of this software is granted only if the user accepts full"
    " responsibility for any undesirable consequences",
    "permission is not granted for the use of any ijg author s name or company name in"
    " advertising or publicity relating to this software",
    # XZ Utils, COPYING
    "acknowledging this somewhere in your software is polite especially if it is"
    " proprietary non free software",
    # the header of Rust's files, which PCG and others took
    "at your option this file may not be copied modified or distributed except"
    " according to those terms",
    "at your option all files in the project carrying such notice may not be copied"
    " modified or distributed except according to those terms",
)
#: What allows, or says what is allowed, in words that a limit has too. It restricts
#: nothing unless its sentence has a word that denies (:data:`_DENIAL`).
_ALLOWS: Final = (
    r"\b(?:permission to use copy modify and distribute this software for"
    r" non commercial or commercial purposes and without fee is hereby granted"
    r"|permission is hereby granted without written agreement and without licen[cs]e"
    r" or royalty fees to use copy modify and distribute"
    r"|allowing anyone to use the code as they wish including making proprietary"
    r" derivatives"
    r"|you re free to use it for commercial and noncommercial application modify and"
    r" redistribute"
    # the Unlicense, and the dedication of docutils
    r"|anyone is free to copy modify publish use compile sell or distribute"
    r" (?:this software|the original sqlite code) either in source code form or as a"
    r" compiled binary for any purpose commercial or non commercial and by any means"
    r"|the work may be freely reproduced distributed transmitted used modified built"
    r" upon or otherwise exploited by anyone for any purpose commercial or non"
    r" commercial and in any way"
    r"|it allows reuse within proprietary software provided all copies"
    r"|all rights not covered below are reserved"
    r"|permissions commercial use modifications distribution private use"
    r"|in jurisdictions that may not recognize the public domain"
    r"|this tool is based on united states law and may not be applicable outside the us"
    rf"|{'|'.join(LIBRARY_WORDS)}"
    r")\b"
)
#: What restricts nothing: the notice of the Apache License on the licence itself, the
#: LLVM exception to it, the end of the GPL on programs of others, what keeps the
#: names and notices of the authors (zlib, the IJG), and what allows, each as it is
#: written: a looser pattern would take in a real limit.
_HARMLESS: Final = re.compile(
    r"\byou may not use (?:this|the) (?:\w+ ){1,2}except in compliance with"
    r" (?:(?:the|this) (?:\w+ ){0,2}licen[cs]e"
    r"|one of (?:the|these) (?:two )?licen[cs]es)\b"
    r"|\bonly in their entirety and only with respect to the combined software\b"
    r"|\bpermit (?:incorporating your program into|linking) proprietary\b"
    r"|\bmust not (?:be misrepresented|claim that you wrote)\b"
    r"|\bshall not be (?:held )?liable\b|\bnot legally required\b"
    r"|\b(?:may |must |shall )?(?:not )?be used to endorse or promote products derived"
    r" from (?:this|the) software without specific prior written permission\b"
    r"|\b(?:may |must |shall )?not be used in advertising or publicity pertaining to"
    r" distribution of the (?:document or )?software without specific written prior"
    r" permission\b"
    r"|\b(?:may|must|shall) not (?:be removed or altered|be used (?:for|in) advertising"
    r"|remove (?:any|the|this) (?:copyright )?notices?"
    r"|alter any of the copyright or licen[cs]e text in that file)\b"
    r"|\byou cannot use the name of the ijg or the libjpeg turbo project"
    r" or the contributors thereof in advertising\b"
    rf"|(?P<allows>{_ALLOWS})"
)
#: How many words on each side of a phrase tell it from a like one.
_AROUND: Final = 4
#: The characters read for them.
_WINDOW: Final = 200
#: What denies, in a sentence, what its other words allow (``No part may be ...``).
_DENIAL: Final = re.compile(
    r"\b(?:no|nobody|none|nor|not|neither|never|cannot|prohibited|forbidden|except"
    r"|unless)\b"
)
_SENTENCE_END: Final = re.compile(r"[.;!?](?=\s)|\n[ \t]*\n")
_WORDS: Final = re.compile(r"[^\W_]+")
#: A letter of another script than the Latin one, whose words are not read.
_OTHER_SCRIPT: Final = re.compile(r"[^\W\d_\u0000-\u024f\u1e00-\u1eff]")
#: What a list of copyrights has before a notice (``Copyright: Copyright (c) ...``).
_NOTICE_LABEL: Final = re.compile(
    r"^[ \t]*copyright:[ \t]+(?=copyright\b)", re.IGNORECASE | re.MULTILINE
)
_MARKUP: Final = re.compile(r"</?[a-z]|&#?\w{2,6};", re.IGNORECASE)
_SIGN: Final = re.compile(r"(?<![\u0370-\u03ff])[\u0370-\u03ff](?![\u0370-\u03ff])")


def is_unread_script(text: str) -> bool:
    """Whether *text* has a letter of another script than the Latin one: its words may
    restrict, and :data:`_RESTRICTING` does not tell. A Greek letter that stands alone
    is a sign (``\u03bcm``), and a ligature its letters."""
    plain = _SIGN.sub("", unicodedata.normalize("NFKC", text))
    return _OTHER_SCRIPT.search(plain) is not None


def _denied(text: str, harmless: Sequence[re.Match[str]], words: str) -> set[int]:
    """The place in *words*, those of *text*, of each of *harmless* that allows in a
    sentence with a word that denies, outside what is harmless."""
    allows = [one for one in harmless if one["allows"]]
    if not allows:
        return set()
    found = list(_WORDS.finditer(text))
    starts = [0, *accumulate(len(word[0]) + 1 for word in found)]
    ends = [end.start() for end in _SENTENCE_END.finditer(text)]

    def sentence(place: int) -> int:
        word = found[bisect_right(starts, place) - 1]
        return bisect_left(ends, word.start())

    others = _HARMLESS.sub(lambda one: " " * len(one[0]), words)
    denying = {sentence(one.start()) for one in _DENIAL.finditer(others)}
    return {
        one.start()
        for one in allows
        if denying.intersection(
            range(sentence(one.start()), sentence(one.end() - 1) + 1)
        )
    }


def _words_of(text: str) -> str:
    """The words of *text*, parted by one space, without what restricts nothing."""
    text = text.casefold()
    words = " ".join(_WORDS.findall(text))
    denied = _denied(text, list(_HARMLESS.finditer(words)), words)
    return _HARMLESS.sub(lambda one: one[0] if one.start() in denied else "", words)


def _has_limit(text: str, texts: Sequence[str]) -> bool:
    """Whether the words of *text* have a phrase that restricts, which does not stand
    with the :data:`_AROUND` words on each side in one of *texts*, in words too."""
    words = _words_of(text)
    known: set[str] = set()
    for found in _RESTRICTING.finditer(words):
        before = words[max(0, found.start() - _WINDOW) : found.start()].split()
        after = words[found.end() : found.end() + _WINDOW].split()
        around = (*before[-_AROUND:], found[0], *after[:_AROUND])
        phrase = f" {' '.join(around)} "
        if phrase not in known and not any(phrase in one for one in texts):
            return True
        known.add(phrase)
    return False


def restricts(text: str, texts: Collection[str] = ()) -> bool:
    """Whether *text* has one of the phrases that restrict (:data:`_RESTRICTING`), the
    name of the Commons Clause, or words in a script that is not read, but in its
    copyright lines. A phrase that one of the licence *texts* has in the same words is
    that of another copy of it."""
    # the words of a page too, where a tag or a reference parts them
    given = (text, plain_text(text)) if _MARKUP.search(text) else (text,)
    said = [f" {_words_of(one)} " for one in texts]
    return (
        any(_has_limit(one, said) for one in given)
        or names_commons_clause(text)
        or is_unread_script(without_copyright_lines(_NOTICE_LABEL.sub("", text)))
    )
