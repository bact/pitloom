# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The names of the Creative Commons licences as their ids are written: one word more
(``CC BY-SA``, ``Attribution-NoDerivs``) is another licence.

See also: :mod:`pitloom.extract._license_value_names` (values) and
:mod:`pitloom.extract._license_named_in_text` (licence files).
"""

from __future__ import annotations

import re
from typing import Final

__all__ = ["with_creative_commons_ids"]

#: What may stand between two words of a name: a new line of a comment too.
_GAP: Final = r"[\s*#/>-]{1,40}"
_TERM: Final = (
    rf"{_GAP}(?:nc|nd|sa|non(?:{_GAP})?commercial"
    rf"|no(?:{_GAP})?deriv(?:ative)?s?(?:{_GAP}works)?|share(?:{_GAP})?alike)\b"
)
_VERSION: Final = rf"{_GAP}v?(?P<version>[1-4](?:\.\d)?)\b(?!\.\d)"
#: ``Attribution`` alone is the name where a term or a version follows, as in the title
#: of the licence; that of ``MIT No Attribution`` is not.
_NAME: Final = re.compile(
    rf"(?:\b(?:creative{_GAP}commons(?:{_GAP}licen[cs]e)?|cc){_GAP}(?:by|attribution)\b"
    rf"|(?<!\bno[\s-])\battribution(?={_TERM}|{_VERSION.replace('?P<version>', '?:')}))"
    rf"(?P<terms>(?:{_TERM}){{0,3}})(?:{_VERSION}(?P<after>(?:,?{_TERM}){{0,3}}))?"
    rf"(?:{_GAP}(?:deed|generic|international|unported|public(?={_GAP}licen[cs]e))\b)"
    r"{0,3}",
    re.IGNORECASE,
)
#: A name in words, and the short one in brackets before the version.
_TWICE: Final = re.compile(r"\b(CC-BY(?:-NC|-ND|-SA){0,3})\s{1,3}\(\1\)(?=\s)")
#: CC0, as its notice has it: with its title, or by its page.
_ZERO: Final = re.compile(
    rf"(?<![\w./-])(?:creative{_GAP}commons{_GAP})?cc0(?:{_GAP}v?1\.0)?"
    rf"(?:{_GAP}universal)?(?:{_GAP}public{_GAP}domain{_GAP}dedication)?(?![\w-]|\.\w)"
    r"|https?://creativecommons\.org/publicdomain/zero/1\.0\b/?",
    re.IGNORECASE,
)
#: The page of one of the licences, its text or summary too, that of a country
#: (``/3.0/us/``) and in a language (``deed.pt-br``).
_PAGE: Final = re.compile(
    r"https?://(?:www\.)?creativecommons\.org/licenses/(by(?:-(?:nc|nd|sa)){0,2})"
    r"/([1-4]\.\d)\b(?:/[a-z]{2,3}(?![\w.-]))?"
    r"(?:/(?:(?:deed|legalcode)(?:\.[a-z]{2,5}(?:[_-][a-z]{2,4})?){0,2})?(?![\w-]))?",
    re.IGNORECASE,
)
#: The terms, by the letters that each starts with, in the order that an id has them.
_TERMS: Final = (("NC", ("nc", "non")), ("ND", ("nd", "no")), ("SA", ("sa", "sh")))


def _as_id(name: re.Match[str]) -> str:
    terms = f"{name['terms']} {name['after'] or ''}"  # also ``CC BY 4.0 NC``
    given = re.split(r"[\s,*#/>-]+", terms.casefold())
    parts = ["CC-BY"]
    for term, starts in _TERMS:
        words = [word for word in given if word.startswith(starts)]
        if term == "ND":
            words = [word for word in words if not word.startswith("non")]
        parts += [term] if words else []
    version = name["version"]
    if version is not None:
        parts.append(version if "." in version else f"{version}.0")
    return "-".join(parts)


def with_creative_commons_ids(text: str) -> str:
    """*text* with each name of a Creative Commons licence as its id
    (``CC-BY-NC-SA-4.0``; ``CC-BY`` where no version is told; ``CC0-1.0``), and so the
    page of one."""
    text = _PAGE.sub(lambda page: f"CC-{page[1].upper()}-{page[2]}", text)
    text = _NAME.sub(_as_id, _ZERO.sub("CC0-1.0", text))
    return _NAME.sub(_as_id, _TWICE.sub(r"\1", text))
