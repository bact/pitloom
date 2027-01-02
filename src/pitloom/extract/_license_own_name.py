# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The name that the SPDX licence list gives a licence, in a text, read as its id.

See also: :mod:`pitloom.extract._license_creative_commons` (other spellings of a
family), :mod:`pitloom.extract._license_value_names` (values) and
:mod:`pitloom.extract._license_named_in_text` (licence files).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from pitloom.extract._license_words import listed_name

__all__ = ["ID", "ids_of", "with_own_names"]

#: An SPDX id, with its letters, digits, ``-``, ``.`` and ``+``, whole.
ID: Final = re.compile(r"[A-Za-z0-9](?:[\w.+-]*[A-Za-z0-9+])?")
#: The operators of an expression, which are no ids.
_OPERATORS: Final = frozenset("and or with".split())
#: A word of a name in the licence list, and what may stand between two of them.
_NAME_WORD: Final = re.compile(r"[^\W_]+")
_BETWEEN: Final = r"[\W_]{1,40}"
#: What names a licence too, and no other.
_ALSO: Final = {
    "0BSD": ("Zero-Clause BSD",),
    "Unlicense": (
        "This is free and unencumbered software released into the public domain",
    ),
    "WTFPL": ("Do What The Fuck You Want To Public License",),
}
#: The ends of a name that is no part of a link, a path or a longer version.
_START: Final = r"(?<![\w./-])"
_END: Final = r"(?![\w/-]|\.\w)"


def ids_of(licences: Sequence[str]) -> set[str]:
    """The ids that the expressions *licences* hold."""
    words = {one for licence in licences for one in ID.findall(licence)}
    return {one for one in words if one.casefold() not in _OPERATORS}


def with_own_names(text: str, licences: Sequence[str]) -> str:
    """*text* with the name that the SPDX licence list gives each of *licences* as its
    id: no word of a licence's own name (``No Attribution``) then denies or limits."""
    for one in sorted(ids_of(licences)):
        for name in (listed_name(one) or "", *_ALSO.get(one, ())):
            words = _NAME_WORD.findall(name)
            if len(words) < 2:
                continue
            each = (re.sub("licen[cs]e", "licen[cs]e", word.lower()) for word in words)
            whole = rf"{_START}{_BETWEEN.join(each)}{_END}"
            text = re.sub(whole, one, text, flags=re.IGNORECASE)
    return text
