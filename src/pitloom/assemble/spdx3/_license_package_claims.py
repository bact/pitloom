# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance of a package's licences, on the package: one entry,
``license``, that holds a claim for each licence declared, in the order of
the relationships, then one for the licence concluded.

Sources that declare one licence are one claim: the one that states it
stands, before one whose text was matched, and the others are in its
``agrees``. Each claim holds the licence as the SBOM records it and how that
differs from what was written. The licence element, which packages share, and
the relationship hold no entry.

See also: :mod:`pitloom.assemble.spdx3._license_conclusion` (the elements and
relationships of the same licences) and :mod:`pitloom.extract._license_root`
(which licences those are).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Sequence
from dataclasses import replace
from typing import Final

from pitloom.__about__ import __version__
from pitloom.assemble.spdx3._license_elements import element_name, recorded_licence
from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry, LegacyEntry, entry_claims
from pitloom.core.field_conflict import agreeing_of
from pitloom.core.installed_tool import versioned_tool
from pitloom.core.invalid_claim import caller_entry
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_licence_entry import ChangeFacets
from pitloom.core.license_text_ref import text_ref
from pitloom.extract._license_change import value_change
from pitloom.extract._license_classify import ClassifiedLicense
from pitloom.extract._license_compare import same_place
from pitloom.extract._license_resolve import resolve_value
from pitloom.extract._license_root import (
    CONCLUDED_KEY,
    DECLARED_KEY,
    RootLicence,
    RootLicences,
)
from pitloom.extract._licenseid_tool import names_version
from pitloom.messages import emit
from pitloom.messages.claims import TOOL_VERSION_UNREADABLE

__all__ = ["package_licence_entry", "with_licence_claims"]

log: Final = logging.getLogger(__name__)


def _own_claims(entry: str) -> tuple[cm.Claim, ...]:
    """The claims *entry* keeps, that of its licence first. An entry with
    none is a library caller's: the caller's claim, its words the ``Note``."""
    if isinstance(entry, LegacyEntry):
        return (entry.claim, *entry.beside)
    found = entry_claims(entry) if isinstance(entry, cm.ClaimText) else None
    return found or (caller_claim(cm.LICENSE_FIELD, entry.strip() or None),)


def _change(written: str, licence: ClassifiedLicense) -> ChangeFacets:
    """How *licence*, as the SBOM records it, differs from *written*; a
    placeholder (``UNKNOWN``) is re-spelt by Pitloom, as the format's term."""
    if licence.kind == "text":
        return ChangeFacets()
    if licence.resolution is not None:
        found = value_change(written, licence.value, licence.resolution)
    elif written == licence.value:
        found = ChangeFacets()
    else:
        kinds: tuple[cm.ChangeKind, ...] = (cm.CHANGE_RESPELLED,)
        tool = versioned_tool("pitloom", __version__)
        return ChangeFacets(cm.ChangeSteps(written=written, kinds=kinds, tool=tool))
    read = resolve_value(licence.value)
    if read is None:
        return found
    # the deprecated ids of the value recorded, not of the one written
    recorded = value_change(licence.value, licence.value, read)
    return found._replace(superseded=recorded.superseded)


def _shown(licence: ClassifiedLicense) -> str:
    """The value of a claim of *licence*: the expression, ``NONE`` or
    ``NOASSERTION``; a text by its words when they are the whole name of its
    element, else by the ``LicenseRef-`` the relationship is to."""
    value = licence.value
    if licence.kind != "text" or element_name(value) == value:
        return value
    return text_ref(value)


def _with_value(claim: cm.Claim, written: str, licence: ClassifiedLicense) -> cm.Claim:
    """*claim*, of the *licence* read from *written*, with its value and how
    that was changed. A claim holds one ``Tool``: that of the change, before
    the build backend that handed the value on."""
    if claim.value is not None:
        return replace(claim, field=cm.LICENSE_FIELD)
    facets = _change(written, licence)
    if claim.method == cm.MATCHED:
        facets = ChangeFacets(superseded=facets.superseded)
    changed_by = None if facets.change is None else facets.change.tool
    return replace(
        claim,
        field=cm.LICENSE_FIELD,
        value=_shown(licence),
        tool=claim.tool if changed_by is None else None,
        **facets._asdict(),
    )


def _claims_of(licence: RootLicence) -> tuple[cm.Claim, ...]:
    """The claims of *licence*, its own first; none when its value states no
    licence, which no element holds."""
    read = recorded_licence(licence.value)
    if read is None:
        return ()
    own, *beside = _own_claims(licence.entry)
    return (_with_value(own, licence.value.strip(), read), *beside)


def _one_statement(first: cm.Claim, second: cm.Claim) -> bool:
    """Whether two claims are of one file or record, which agrees with
    itself: two keys of it are one source."""
    if first.source is None or second.source is None:
        return False
    return same_place(first.source, second.source)


def _agreed(claims: Sequence[cm.Claim]) -> cm.Claim:
    """The one claim of *claims*, of one licence: the first that states it,
    else the first, with each other source in ``agrees``."""
    stands = next((c for c in claims if c.method != cm.MATCHED), claims[0])
    agrees = list(stands.agrees)
    met = [stands]
    for claim in claims:
        if any(_one_statement(claim, one) for one in met):
            continue
        met.append(claim)
        agrees += (one for one in agreeing_of(claim) if one not in agrees)
    return replace(stands, agrees=tuple(agrees))


def _declared(licences: Iterable[RootLicence]) -> list[cm.Claim]:
    """The claims of the *licences* declared, one for each value, then what
    was stated beside each that says less (``BSD License``)."""
    by_value: dict[str | None, list[cm.Claim]] = {}
    beside: list[cm.Claim] = []
    for licence in licences:
        own, *more = _claims_of(licence) or (None,)
        if own is None:
            continue
        by_value.setdefault(own.value, []).append(own)
        beside += (claim for claim in more if claim and claim not in beside)
    return [*map(_agreed, by_value.values()), *beside]


def _say_unversioned(claims: Iterable[cm.Claim]) -> None:
    """One ``WARNING:`` when one of *claims* names LicenseID, which matched
    its text, and no version of it."""
    for claim in claims:
        for tool in (claim.tool, *(one.tool for one in claim.agrees)):
            if tool is not None and not names_version(tool):
                once = f"tool-version|{tool}"
                found = TOOL_VERSION_UNREADABLE
                emit(log, found, logging.WARNING, once=once, module=tool)


def package_licence_entry(licences: RootLicences) -> ClaimEntry | None:
    """The ``license`` entry of the package of *licences* (see the module);
    ``None`` when it has none.

    Raises:
        pitloom.messages.CodedValueError: A claim a library caller gave for a
            licence breaks a rule (``claim-invalid/entry``).
    """
    claims = _declared(licences.declared)
    if licences.concluded is not None:
        claims += _claims_of(licences.concluded)
    if not claims:
        return None
    _say_unversioned(claims)
    return caller_entry(*claims, of=DECLARED_KEY)


def with_licence_claims(
    entries: dict[str, str], licences: RootLicences
) -> dict[str, str]:
    """*entries*, a package's, with that of its *licences*: the one of the
    field ``license`` replaced (kept when there is none), and none of the
    licence concluded apart from it."""
    held = {key: text for key, text in entries.items() if key != CONCLUDED_KEY}
    entry = package_licence_entry(licences)
    if entry is not None:
        held[DECLARED_KEY] = entry
    return held
