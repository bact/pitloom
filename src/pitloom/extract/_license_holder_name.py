# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A word of limit that is part of a holder's name in a copyright notice
(``Agent Paid Ltd``).

See also: :mod:`pitloom.extract._license_changed_words` (which words limit).
"""

from __future__ import annotations

import re
from typing import Final

from licenseid.comparetypes import TextRun

__all__ = ["without_holder_name"]

#: The words of limit or use that a holder may be named by (``Agent Paid Ltd``,
#: ``Browser Use``).
_NAME_WORDS: Final = frozenset(
    "charge commercial cost fee paid pay permit price purpose purposes resale sale "
    "sell use uses".split()
)


def without_holder_name(limits: set[str], run: TextRun) -> set[str]:
    """*limits*, of the copyright notice that *run* is, less the only one where it
    is part of a name."""
    if len(limits) != 1 or not limits <= _NAME_WORDS:
        return limits
    return {word for word in limits if not _is_name(run, word)}


def _is_name(run: TextRun, word: str) -> bool:
    """Whether *word*, of the copyright notice that *run* is, is part of a name
    each time it stands there: capitalised, right after a capitalised word, and
    not before ``use`` or ``licence``."""
    text = run["file_text"] or ""
    named = re.findall(
        rf"(?<![\w&'-])[A-Z](?:\.|[\w&'-]*)[ \t]+{word.capitalize()}\b"
        r"(?![ \t]+(?i:use|licen[cs]e))",
        text,
    )
    everywhere = re.findall(rf"\b{word}\b", text, re.IGNORECASE)
    return bool(named) and len(named) == len(everywhere)
