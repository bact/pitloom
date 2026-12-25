# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims a licence's provenance entry keeps, whoever wrote it.

See also: :mod:`pitloom.assemble.spdx3._license_package_claims` (the claims
the SBOM records) and :mod:`pitloom.core.dataset_merge` (a dataset two
sources state a licence of).
"""

from __future__ import annotations

from pitloom.core import claim as cm
from pitloom.core.claim.entry import LegacyEntry, entry_claims
from pitloom.core.invocation import caller_claim

__all__ = ["licence_claims"]


def licence_claims(entry: str, argument: str) -> tuple[cm.Claim, ...]:
    """The claims *entry* keeps, that of its licence first. An entry with
    none is a library caller's: the claim of the caller, who gave the licence
    as *argument*, its words the ``Note``."""
    if isinstance(entry, LegacyEntry):
        return (entry.claim, *entry.beside)
    found = entry_claims(entry) if isinstance(entry, cm.ClaimText) else None
    if found:
        return found
    words = entry.strip() or None
    return (caller_claim(cm.LICENSE_FIELD, words, argument=argument),)
