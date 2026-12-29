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
from pitloom.core.invalid_claim import given_claims
from pitloom.core.invocation import caller_claim

__all__ = ["licence_claims"]


def licence_claims(
    entry: str, argument: str, key: str = cm.LICENSE_FIELD
) -> tuple[cm.Claim, ...]:
    """The claims *entry*, given under *key*, keeps, that of its licence
    first; of no entry (a blank one), the claim of the library caller, who
    gave the licence as *argument*.

    Raises:
        pitloom.messages.CodedValueError: *entry* is a caller's text, or its
            claim string that does not read whole (``claim-invalid/entry``).
    """
    claims = given_claims(entry, key)
    return claims or (caller_claim(cm.LICENSE_FIELD, argument=argument),)
