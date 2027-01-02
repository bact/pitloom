# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence with the Commons Clause, which takes the right to sell away from it.

The clause is no SPDX licence and no SPDX exception, so what it is added to (the whole
text of MIT, the notice of Apache-2.0) is not that licence any more: none is read.

See also: :mod:`pitloom.extract._license_limits` (other words that restrict).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from licenseid import Detection, LicenseDetector

from pitloom.extract._license_html_text import parseable

__all__ = ["matches_but_clause", "names_commons_clause"]

#: What may stand between two words of the name: the end of a line of a comment, a tag
#: or a comment of HTML. No character is read in two ways, or the time grows with the
#: power of their number.
_TAG: Final = r"<(?:/?[a-z][^<>]{0,40}|!--[^<>]{0,40}--)>"
_ENTITY: Final = r"&#?\w{2,6};"
_BETWEEN: Final = rf"(?:{_TAG}|(?!{_TAG})<|{_ENTITY}|(?!{_ENTITY})&|[^\w<&]|_){{0,20}}"
#: The start and the end of a word, which ``_`` is no part of (``__Commons Clause__``).
_START: Final = r"(?<![^\W_])"
_END: Final = r"(?![^\W_])"
#: The name, and with *creative* a clause of Creative Commons, which is another.
_CLAUSE: Final = re.compile(
    rf"(?P<creative>{_START}creative{_BETWEEN})?"
    rf"{_START}commons{_BETWEEN}clause{_END}",
    re.IGNORECASE,
)


def names_commons_clause(text: str) -> bool:
    """Whether *text* names the Commons Clause, as its own text does."""
    return any(found["creative"] is None for found in _CLAUSE.finditer(text))


def matches_but_clause(
    detector: LicenseDetector, text: str, *, exclude: Sequence[str] = ()
) -> Sequence[Detection]:
    """LicenseID's matches for *text*, without the licences *exclude*: none for a text
    that names the Commons Clause, but for an ``SPDX-License-Identifier`` tag that names
    it too (``MIT AND LicenseRef-Commons-Clause``). Raises what LicenseID raises."""
    text = parseable(text)
    if exclude:
        found: Sequence[Detection] = detector.detect(text, exclude=list(exclude))
    else:
        found = detector.detect(text)
    if not names_commons_clause(text):
        return found
    return [row for row in found if names_commons_clause(str(row["expression"]))]
