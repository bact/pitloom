# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Licences and claims made by hand for the tests of a package's licence entry
(test_license_package_claims.py, test_license_caller_claims.py)."""

from __future__ import annotations

from importlib.metadata import version
from typing import Any, Final

from pitloom.assemble.spdx3._license_package_claims import with_licence_claims
from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry, LegacyEntry
from pitloom.extract._license_root import RootLicence, RootLicences

#: LicenseID as a claim names it.
TOOL: Final = f"licenseid {version('licenseid')}"
#: The facets of a licence text's match.
MATCHED: Final[dict[str, Any]] = {
    "method": cm.MATCHED,
    "technique": cm.TECHNIQUE_LICENSE_TEXT,
    "tool": TOOL,
}


def licence(value: str, claim: cm.Claim) -> RootLicence:
    """The licence *value*, as a reader of Pitloom's gives it with *claim*."""
    return RootLicence(value, LegacyEntry.of("Source: x", claim))


def claim_of(
    source: str, location: str | None = None, container: str | None = None, **more: Any
) -> cm.Claim:
    """The originator's claim of a licence in the file *source*."""
    kind: cm.SourceKind = cm.KIND_MANIFEST
    ref = cm.SourceRef(label=source, kind=kind, location=location, container=container)
    facets: dict[str, Any] = {"asserter": cm.ORIGINATOR, "basis": cm.DECLARED, **more}
    return cm.Claim(field=cm.LICENSE_FIELD, source=ref, **facets)


def entry_of(*licences: RootLicence) -> tuple[cm.Claim, ...]:
    """The claims of the entry of a package that declares *licences*."""
    entry = with_licence_claims({}, RootLicences(licences))["license"]
    assert isinstance(entry, ClaimEntry)
    return entry.claims
