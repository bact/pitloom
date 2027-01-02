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
from typing import Final

from pitloom.extract._license_commons_clause import names_commons_clause
from pitloom.extract._license_html_text import plain_text
from pitloom.extract._license_notice import without_copyright_lines

__all__ = ["is_unread_script", "restricts"]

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
    r")\b"
)
#: What restricts nothing: the notice of the Apache License on the licence itself, the
#: LLVM exception to it, the end of the GPL on programs of others, what keeps the
#: names and notices of the authors (zlib, the IJG), and what allows more in words that
#: also limit, each as it is written: a looser pattern would take in a real limit.
_HARMLESS: Final = re.compile(
    r"\byou may not use (?:this|the) (?:\w+ ){1,2}except in compliance with"
    r" (?:(?:the|this) (?:\w+ ){0,2}licen[cs]e"
    r"|one of (?:the|these) (?:two )?licen[cs]es)\b"
    r"|\bonly in their entirety and only with respect to the combined software\b"
    r"|\bpermit (?:incorporating your program into|linking) proprietary\b"
    r"|\bmust not (?:be misrepresented|claim that you wrote)\b"
    r"|\bshall not be (?:held )?liable\b"
    r"|\b(?:may|must|shall) not (?:be removed or altered|be used (?:for|in) advertising"
    r"|remove (?:any|the|this) (?:copyright )?notices?"
    r"|alter any of the copyright or licen[cs]e text in that file)\b"
    r"|\byou cannot use the name of the ijg or the libjpeg turbo project"
    r" or the contributors thereof in advertising\b"
    r"|\bpermission is hereby granted without written agreement and without licen[cs]e"
    r" or royalty fees to use copy modify and distribute\b"
    r"|\bas they wish including making proprietary derivatives\b"
    r"|\bfree to use it for commercial and noncommercial application modify and"
    r" redistribute\b"
    r"|\ball rights not covered below are reserved\b"
    r"|\bit allows reuse within proprietary software provided all copies\b"
    r"|\bpermissions commercial use modifications distribution private use\b"
    r"|\bin jurisdictions that may not recognize the public domain\b"
)
_WORDS: Final = re.compile(r"[^\W_]+")
#: A letter of another script than the Latin one, whose words are not read.
_OTHER_SCRIPT: Final = re.compile(r"[^\W\d_\u0000-\u024f\u1e00-\u1eff]")
_MARKUP: Final = re.compile(r"</?[a-z]|&#?\w{2,6};", re.IGNORECASE)
_SIGN: Final = re.compile(r"(?<![\u0370-\u03ff])[\u0370-\u03ff](?![\u0370-\u03ff])")


def is_unread_script(text: str) -> bool:
    """Whether *text* has a letter of another script than the Latin one: its words may
    restrict, and :data:`_RESTRICTING` does not tell. A Greek letter that stands alone
    is a sign (``\u03bcm``), and a ligature its letters."""
    plain = _SIGN.sub("", unicodedata.normalize("NFKC", text))
    return _OTHER_SCRIPT.search(plain) is not None


def _has_limit(text: str) -> bool:
    words = _HARMLESS.sub("", " ".join(_WORDS.findall(text.casefold())))
    return _RESTRICTING.search(words) is not None


def restricts(text: str) -> bool:
    """Whether *text* has one of the phrases that restrict (:data:`_RESTRICTING`), the
    name of the Commons Clause, or words in a script that is not read, but in its
    copyright lines."""
    # the words of a page too, where a tag or a reference parts them
    given = (text, plain_text(text)) if _MARKUP.search(text) else (text,)
    return (
        any(_has_limit(one) for one in given)
        or names_commons_clause(text)
        or is_unread_script(without_copyright_lines(text))
    )
