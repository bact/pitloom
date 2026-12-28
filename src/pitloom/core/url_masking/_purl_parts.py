# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The parts of a PURL the detector and the masker read, and the decode
depths of one.

See also: :mod:`pitloom.core.url_masking._hits`. Standard library only.
"""

from __future__ import annotations

import re
from urllib.parse import unquote

__all__ = [
    "PURL_DECODE_ROUNDS",
    "purl_qualifiers",
    "purl_version",
    "qualifier_levels",
]

#: How many times a PURL qualifier value is percent-decoded at most (a value
#: that is a URL encoded twice: ``%253A``).
PURL_DECODE_ROUNDS = 5
_PURL_VERSION = re.compile(r"(?<![/:])@(.+)", re.DOTALL)


def purl_version(head: str) -> re.Match[str] | None:
    """The ``@`` and version of *head*, a PURL before its qualifiers and
    subpath: from the first ``@`` that opens no npm scope."""
    return _PURL_VERSION.search(head)


def purl_qualifiers(purl: str) -> tuple[str, list[str]]:
    """*purl* as (the part before ``?``, its qualifiers), a ``#`` and what
    follows it kept in the last qualifier (:mod:`pitloom.core.url_masking._hits`); no
    qualifiers when it has no ``?``."""
    head, mark, rest = purl.partition("?")
    return head, rest.split("&") if mark else []


def qualifier_levels(value: str) -> tuple[list[str], bool]:
    """*value* as written and after each percent-decode that changes it, at
    most :data:`PURL_DECODE_ROUNDS`, and whether one more would still
    change it."""
    levels = [value]
    for _ in range(PURL_DECODE_ROUNDS):
        plain = unquote(levels[-1])
        if plain == levels[-1]:
            return levels, False
        levels.append(plain)
    return levels, unquote(levels[-1]) != levels[-1]
