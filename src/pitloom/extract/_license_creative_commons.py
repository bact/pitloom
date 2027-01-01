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

_NAME: Final = re.compile(
    r"\b(?:creative\s{1,3}commons|cc)[\s-]{1,3}(?:by|attribution)\b"
    r"(?P<terms>(?:[\s-]{1,3}(?:nc|nd|sa|non[\s-]?commercial"
    r"|no[\s-]?deriv(?:ative)?s|share[\s-]?alike)\b){0,3})"
    r"(?:[\s-]{1,3}v?(?P<version>[1-4]\.[05])\b)?"
    r"(?:\s{1,3}(?:generic|international|unported)\b)?",
    re.IGNORECASE,
)
#: The terms, by the letters that each starts with, in the order that an id has them.
_TERMS: Final = (("NC", ("nc", "non")), ("ND", ("nd", "no")), ("SA", ("sa", "sh")))


def _as_id(name: re.Match[str]) -> str:
    given = re.split(r"[\s-]+", name["terms"].casefold())
    parts = ["CC-BY"]
    for term, starts in _TERMS:
        words = [word for word in given if word.startswith(starts)]
        if term == "ND":
            words = [word for word in words if not word.startswith("non")]
        parts += [term] if words else []
    return "-".join([*parts, *filter(None, [name["version"]])])


def with_creative_commons_ids(text: str) -> str:
    """*text* with each name of a Creative Commons licence as its id
    (``CC-BY-NC-SA-4.0``; ``CC-BY`` where no version is told)."""
    return _NAME.sub(_as_id, text)
