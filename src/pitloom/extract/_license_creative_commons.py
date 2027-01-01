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
_NAME: Final = re.compile(
    rf"\b(?:creative{_GAP}commons|cc){_GAP}(?:by|attribution)\b"
    rf"(?P<terms>(?:{_GAP}(?:nc|nd|sa|non(?:{_GAP})?commercial"
    rf"|no(?:{_GAP})?deriv(?:ative)?s?(?:{_GAP}works)?|share(?:{_GAP})?alike)\b){{0,3}})"
    rf"(?:{_GAP}v?(?P<version>[1-4]\.[05])\b)?"
    rf"(?:{_GAP}(?:generic|international|unported)\b)?",
    re.IGNORECASE,
)
_ZERO: Final = re.compile(rf"\bcreative{_GAP}commons{_GAP}(?=cc0\b)", re.IGNORECASE)
#: The terms, by the letters that each starts with, in the order that an id has them.
_TERMS: Final = (("NC", ("nc", "non")), ("ND", ("nd", "no")), ("SA", ("sa", "sh")))


def _as_id(name: re.Match[str]) -> str:
    given = re.split(r"[\s*#/>-]+", name["terms"].casefold())
    parts = ["CC-BY"]
    for term, starts in _TERMS:
        words = [word for word in given if word.startswith(starts)]
        if term == "ND":
            words = [word for word in words if not word.startswith("non")]
        parts += [term] if words else []
    return "-".join([*parts, *filter(None, [name["version"]])])


def with_creative_commons_ids(text: str) -> str:
    """*text* with each name of a Creative Commons licence as its id
    (``CC-BY-NC-SA-4.0``; ``CC-BY`` where no version is told; ``CC0``)."""
    return _NAME.sub(_as_id, _ZERO.sub("", text))
