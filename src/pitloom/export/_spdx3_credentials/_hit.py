# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The credential in one value the check reads.

See also: :mod:`pitloom.export._spdx3_credentials._find` (the walk that asks).
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Final

from pitloom.core.unkept_params import shown_masked
from pitloom.core.untrusted_text import unescape_display_controls_any
from pitloom.core.url_masking import (
    TOKEN_RE,
    find_url_credentials,
    without_url_spaces,
)
from pitloom.messages import cut_name

if TYPE_CHECKING:
    from pitloom.core.url_masking import Finding
    from pitloom.export._spdx3_credentials._fields import Reading

__all__ = ["hit_alone", "read_hit"]

#: What a line says in place of a credential that cannot be shown alone.
_UNSHOWN: Final = "(not shown, in a statement read as text)"
#: What ends a URL standing in JSON, prose or a list.
_DELIMITER_RE: Final = re.compile(r"""[\s"'`<>\\,;(){}\[\]|]+""")
_URL_START_RE: Final = re.compile(r"(?:[A-Za-z][A-Za-z0-9+.-]{0,19}:)?//")
#: A relative address with a parameter (``org/m?code=x``).
_RELATIVE_RE: Final = re.compile(r"[\w.~/-]*\?[^=]*=.*")
#: A URL cut inside its user information: a ``:`` with no port and no ``@``.
_CUT_RE: Final = re.compile(r"//[^/?#@\[]*:(?!\d*(?:[/?#]|$))[^/?#@]*(?:[/?#]|$)")


def _first_hit(read: str, reading: Reading) -> Finding | None:
    """The first strong credential in *read*, else the first weak one, read
    as *reading* says; ``None`` for none."""
    hits = find_url_credentials(
        read, scp=reading.scp, account=reading.account, embedded=reading.embedded
    )
    return next((hit for hit in hits if not hit.weak), hits[0] if hits else None)


def read_hit(value: str, reading: Reading) -> tuple[str, Finding] | None:
    """*value* as read and the first strong credential in it, else the first
    weak one; ``None`` for none. Read as written, then with every
    display escape written back, whichever field holds it
    (:func:`~pitloom.core.untrusted_text.unescape_display_controls_any`):
    the display escape of a build or a merge runs before this check, as
    text, percent-encoded or in JSON by the property, so a format character
    in front of a scheme or inside a parameter name hides nothing."""
    weak = None
    for read in dict.fromkeys((value, unescape_display_controls_any(value))):
        hit = _first_hit(read, reading)
        if hit is not None and not hit.weak:
            return read, hit
        if weak is None and hit is not None:
            weak = (read, hit)
    return weak


def _candidate(word: str) -> str:
    """The URL or access token in *word*, with nothing before it; ``""``."""
    start = _URL_START_RE.search(word)
    if start is not None:
        url = word[start.start() :]
        return "" if _CUT_RE.search(url) else url
    if _RELATIVE_RE.fullmatch(word):
        return word
    token = TOKEN_RE.search(word)
    return "" if token is None else token[0]


def hit_alone(value: str, weak: bool, reading: Reading) -> str:
    """The first URL or access token of *value* that holds a credential of
    that strength, masked and cut, with nothing around it: what a line shows
    of text whose neighbours may be secrets too; else :data:`_UNSHOWN`."""
    for word in _DELIMITER_RE.split(without_url_spaces(value)):
        url = _candidate(word)
        if not url:
            continue
        hit = read_hit(url, reading)
        shown = shown_masked(url if hit is None else hit[0])
        if "***" in shown and (weak or (hit is not None and not hit[1].weak)):
            return cut_name(shown)
    return _UNSHOWN
