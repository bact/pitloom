# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a line of a comment is meant as a claim string.

See also: :func:`pitloom.core.claim.parse_claim_string` (the reader, which
says what does not read).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Final

__all__ = ["CLAIM_START", "claim_lines", "is_claim_line"]

#: How a claim string that names its source starts.
CLAIM_START: Final = "Source: "
#: A second key: a comment with ``Source: `` alone is anyone's text.
#: ``Role`` is the key of the marker lines of an earlier enrichment skill.
_SECOND_KEY: Final = re.compile(r"\|\s*(?:Kind|Asserter|Basis|Role): ")
_PARTS: Final = re.compile(rf"\n|; (?={CLAIM_START})")


def claim_lines(comment: str) -> Iterator[str]:
    """Each claim line of *comment* (:func:`is_claim_line`): a line, or what
    follows ``; `` where a merge joined two comments."""
    for part in _PARTS.split(comment):
        if is_claim_line(part):
            yield part.lstrip().rstrip("\r")


def is_claim_line(line: str) -> bool:
    """Whether *line*, one line of a comment, starts :data:`CLAIM_START`
    and holds a ``Kind``, ``Asserter``, ``Basis`` or ``Role`` segment."""
    text = line.lstrip()
    return text.startswith(CLAIM_START) and _SECOND_KEY.search(text) is not None
