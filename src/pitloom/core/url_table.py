# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one rule by which a URL table's label stated empty or as the
placeholder ``UNKNOWN`` takes another source's URL of the same label, with
that label's claim (value-strength.md, rule 2: a placeholder states
nothing, so it never hides a value another source states).

See also: :mod:`pitloom.core.value_strength` (the classes),
:func:`pitloom.core.value_strength.overrides` (the rule within one source).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pitloom.core.claim import ClaimText
from pitloom.core.claim.entry import entry_claims
from pitloom.core.field_origin import project_url_field
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.value_strength import is_claim

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pitloom.core.claim import Claim
    from pitloom.core.claim.entry import ClaimEntry

__all__ = ["filled_urls"]


def _claims(entry: str | None) -> tuple[Claim, ...] | None:
    """The claims of *entry*, a provenance entry; ``None`` when it is not
    in the claim form."""
    return entry_claims(entry) if isinstance(entry, ClaimText) else None


def filled_urls(
    urls: Mapping[str, str],
    entry: str | None,
    other_urls: Mapping[str, str],
    other_entry: str | None,
) -> tuple[dict[str, str], ClaimEntry] | None:
    """*urls* (its provenance *entry*) with each label it holds empty or
    as a placeholder taking *other_urls*'s URL of that label where that is
    a claim, the label's claim from *other_entry* replacing its own: the
    table and its new entry. A label only *other_urls* holds is not added
    (the first source's table stands whole). ``None`` when no label is
    filled, when either entry is not in the claim form, or when
    *other_entry* names no claim of a label to fill."""
    filled = {
        label: url
        for label, url in other_urls.items()
        if label in urls and not is_claim("url", urls[label]) and is_claim("url", url)
    }
    fields = {project_url_field(label) for label in filled}
    held, other = _claims(entry), _claims(other_entry)
    if not fields or held is None or other is None:
        return None
    added = [claim for claim in other if claim.field in fields]
    if len(added) != len(fields):
        return None
    kept = [claim for claim in held if claim.field not in fields]
    return {**urls, **filled}, claims_entry(*kept, *added)
