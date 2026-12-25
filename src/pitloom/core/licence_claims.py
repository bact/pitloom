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
from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.invalid_claim import given_claims
from pitloom.core.invocation import caller_claim

__all__ = ["licence_claims"]


def licence_claims(
    entry: str, argument: str, key: str = cm.LICENSE_FIELD
) -> tuple[cm.Claim, ...]:
    """The claims *entry*, given under *key*, keeps, that of its licence
    first. A plain string is a library caller's words, whatever they say: the
    claim of the caller, who gave the licence as *argument*, with them as the
    ``Note``.

    Raises:
        pitloom.messages.CodedValueError: *entry* is a caller's claim string
            that does not read whole (``claim-invalid/entry``).
    """
    if isinstance(entry, LegacyEntry):
        return (entry.claim, *entry.beside)
    if isinstance(entry, cm.ClaimText):
        return given_claims(entry, key)
    words = entry.strip() or None
    return (caller_claim(cm.LICENSE_FIELD, words, argument=argument),)
