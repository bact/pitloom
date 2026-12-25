# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims a kept claim's ``Agrees`` names, kept at ``minimal`` detail.

The ``minimal`` rule drops a plain statement of a transparent source (a
model card's ``base_model``); a claim the rule keeps may name that
statement in ``Agrees`` (a weight comparison that agrees with the card).
The names must not dangle, so the entry holding a named claim is kept
too, whatever the rule says of it. So is a plain one of
:data:`AGREED_FIELDS` that itself has ``Agrees``. The ``version`` entry
of a dependency names its lock, whose claim is the main package's
``locked_dependency``: no entry of its own package holds it.

See also: :func:`pitloom.assemble.spdx3._provenance_minimal.filter_high_signal`
(its caller) and :mod:`pitloom.core.claim._agrees` (``Agrees`` itself).
"""

from __future__ import annotations

from collections.abc import Iterable

from pitloom.core.claim import Agreeing, Claim, ClaimText
from pitloom.core.claim.entry import entry_claims

__all__ = ["AGREED_FIELDS", "with_agreed_claims", "with_agreement"]

#: The fields whose entry stays when one of its claims has ``Agrees``: it
#: alone says that several sources state the one value.
AGREED_FIELDS = frozenset({"base_model", "license", "version"})


def with_agreed_claims(
    provenance: dict[str, str], kept: dict[str, str]
) -> dict[str, str]:
    """*kept*, a subset of *provenance*, with every entry of *provenance*
    holding a claim that a claim of a kept entry names in ``Agrees``
    (:func:`_names`), repeated until none is added (a claim kept so may
    name another); in the order of *provenance*."""
    held = set(kept)
    while True:
        agreeing = list(_agrees_of(provenance[field] for field in held))
        added = {
            field
            for field, src in provenance.items()
            if field not in held and _named(src, agreeing)
        }
        if not added:
            return {field: src for field, src in provenance.items() if field in held}
        held |= added


def with_agreement(provenance: dict[str, str], kept: dict[str, str]) -> dict[str, str]:
    """*kept*, the entries of *provenance* that carry high signal, with the
    entry of each claim one of them names in ``Agrees``
    (:func:`with_agreed_claims`), and each entry of :data:`AGREED_FIELDS`
    one of whose claims names who agrees: sources that turned out to state
    one value, which no conflict record says. Such an entry does not keep the
    other entries of the source that agrees."""
    kept = with_agreed_claims(provenance, kept)
    return {
        field: src
        for field, src in provenance.items()
        if field in kept or (field in AGREED_FIELDS and any(_agrees_of([src])))
    }


def _agrees_of(entries: Iterable[str]) -> Iterable[Agreeing]:
    """Every ``Agrees`` entry of the claims of *entries* in the claim form."""
    for src in entries:
        if isinstance(src, ClaimText):
            for found in entry_claims(src) or ():
                yield from found.agrees


def _named(src: str, agreeing: list[Agreeing]) -> bool:
    """Whether *src*, an entry in the claim form, holds a claim one of
    *agreeing* names."""
    if not agreeing or not isinstance(src, ClaimText):
        return False
    claims = entry_claims(src) or ()
    return any(_names(entry, found) for entry in agreeing for found in claims)


def _names(entry: Agreeing, found: Claim) -> bool:
    """Whether the ``Agrees`` *entry* names *found*: its source label is
    *found*'s, and each other facet it sets (kind, asserter, basis, method,
    technique, tool) is *found*'s too."""
    source = found.source
    if source is None:
        return False
    pairs = (
        (entry.source, source.label),
        (entry.kind, source.kind),
        (entry.asserter, found.asserter),
        (entry.basis, found.basis),
        (entry.method, found.method),
        (entry.technique, found.technique),
        (entry.tool, found.tool),
    )
    return all(wanted is None or wanted == got for wanted, got in pairs)
