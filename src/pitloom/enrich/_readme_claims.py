# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims a local model card makes, and the entries of today's form
printed from them.

See also: :mod:`pitloom.enrich.readme` (the enricher).
"""

from __future__ import annotations

from typing import Final

from pitloom.core.claim import (
    DECLARED,
    KIND_CARD,
    ORIGINATOR,
    PARSED,
    TECHNIQUE_URL_PATH,
    Claim,
    SourceRef,
)
from pitloom.core.legacy_entry import NO_FIELD, LegacyForm

__all__ = ["CARD_ENTRY", "CARD_LICENSE_POINTER", "card_claim"]

#: The JSON Pointer of a card's licence.
CARD_LICENSE_POINTER: Final = "#/license"
#: How a card's licence, and a dataset it lists, are written on their
#: element: ``Source: <card file> | Method: yaml_frontmatter``.
CARD_ENTRY: Final = LegacyForm(method="yaml_frontmatter", field=NO_FIELD)


def card_claim(
    card_name: str,
    pointer: str | tuple[str, ...],
    field: str,
    *,
    from_page: bool = False,
) -> Claim:
    """The claim that the card *card_name* beside the model states *field*
    at *pointer* of its front matter: the originator's, ``declared``, read,
    or ``parsed`` by ``url-path`` when it is the id a page URL names
    (*from_page*)."""
    return Claim(
        field=field,
        source=SourceRef(label=card_name, kind=KIND_CARD, location=pointer),
        asserter=ORIGINATOR,
        method=PARSED if from_page else None,
        technique=TECHNIQUE_URL_PATH if from_page else None,
        basis=DECLARED,
    )
