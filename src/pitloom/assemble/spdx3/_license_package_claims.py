# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The provenance of a package's licences, on the package (a model's, a
dataset's or a file's on it: :func:`with_stated_licences`): one entry,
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
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import replace
from typing import Final

from pitloom.__about__ import __version__
from pitloom.assemble.spdx3._conflict_written import StandingRules
from pitloom.assemble.spdx3._license_elements import element_name, recorded_licence
from pitloom.core import claim as cm
from pitloom.core.beside_licences import BesideLicences
from pitloom.core.claim.entry import ClaimEntry, ReadEntry
from pitloom.core.claim_entry import claims_entry
from pitloom.core.dataset_metadata import FurtherLicences
from pitloom.core.field_conflict import agreeing_of
from pitloom.core.installed_tool import versioned_tool
from pitloom.core.invalid_claim import caller_entry, contradicting_entry
from pitloom.core.invocation import called_by_script
from pitloom.core.licence_claims import licence_claims
from pitloom.core.license_text_ref import text_ref
from pitloom.extract._license_change import ValueChange, value_change
from pitloom.extract._license_classify import (
    ClassifiedLicense,
    licence_identity,
    same_licence,
)
from pitloom.extract._license_compare import same_place
from pitloom.extract._license_resolve import resolve_value
from pitloom.extract._license_root import (
    CONCLUDED_KEY,
    DECLARED_KEY,
    LICENCE_ARGUMENTS,
    RootLicence,
    RootLicences,
)
from pitloom.extract._licenseid_tool import licenseid_version, names_version
from pitloom.messages import emit
from pitloom.messages.claims import TOOL_VERSION_UNREADABLE

__all__ = [
    "package_licence_entry",
    "stated_licences",
    "with_licence_claims",
    "with_stated_licences",
]

log: Final = logging.getLogger(__name__)


def _change(written: str, licence: ClassifiedLicense) -> ValueChange:
    """How *licence*, as the SBOM records it, differs from *written*; a
    placeholder (``UNKNOWN``) is re-spelt by Pitloom, as the format's term,
    and ``none`` is ``NONE`` in another case."""
    if licence.kind == "text":
        return ValueChange()
    if licence.resolution is not None:
        found = value_change(written, licence.value, licence.resolution)
    elif written == licence.value:
        found = ValueChange()
    elif written.casefold() == licence.value.casefold():
        return ValueChange(cm.ChangeSteps(kinds=(cm.CHANGE_FORM,)))
    else:
        kinds: tuple[cm.ChangeKind, ...] = (cm.CHANGE_RESPELLED,)
        tool = versioned_tool("pitloom", __version__)
        return ValueChange(cm.ChangeSteps(written=written, kinds=kinds, tool=tool))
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


def licence_claim_value(text: str) -> str | None:
    """The value of a claim of the licence that *text* states; ``None`` when it
    states none."""
    licence = recorded_licence(text)
    return None if licence is None else _shown(licence)


def _is_of(claim: cm.Claim, licence: ClassifiedLicense) -> bool:
    """Whether the value of *claim* is *licence*, however spelt."""
    given = claim.value
    return given is not None and (
        given == _shown(licence) or same_licence(given, licence.value)
    )


def _spelling(
    claim: cm.Claim, written: str, licence: ClassifiedLicense, key: str
) -> tuple[str, ClassifiedLicense]:
    """What was written for *licence*, with its reading: the value of
    *claim*, which a library caller gave under *key*, where it is another
    spelling, else *written*.

    Raises:
        pitloom.messages.CodedValueError: The value of *claim* is another
            licence (``claim-invalid/entry``).
    """
    given = claim.value
    if given is None or given == _shown(licence):
        return written, licence
    read = recorded_licence(given)
    if read is None or not _is_of(claim, licence):
        raise contradicting_entry(key, claim, licence.value)
    return given.strip(), read


def _facets(claim: cm.Claim, found: ValueChange, *, ours: bool) -> ValueChange:
    """What *claim* says of how its value was changed, and what was *found*
    where it says nothing. A claim holds one ``Tool``: that of the change,
    before the build backend that handed the value on, but not before the one
    a library caller names (*ours*: Pitloom made the claim), beside which the
    change is said with no tool of its own, and by its kinds alone in a claim
    of a match, which has no ``Written``."""
    own = ValueChange(
        claim.change, claim.superseded, claim.resolutions, claim.expansions
    )
    superseded = own.superseded or found.superseded
    if own != ValueChange(superseded=own.superseded):
        return own._replace(superseded=superseded)
    if found.change is not None and found.change.tool and claim.tool and not ours:
        written = None if claim.method == cm.MATCHED else found.change.written
        change = replace(found.change, written=written, tool=None)
        found = found._replace(change=change)
    return found._replace(superseded=superseded)


def _with_value(
    claim: cm.Claim, licence: ClassifiedLicense, found: ValueChange, *, ours: bool
) -> cm.Claim:
    """*claim* with the value of *licence* and how it was changed
    (:func:`_facets`). A claim that its value was not read, or only in part,
    has none."""
    if claim.basis in (cm.NOT_MEASURED, cm.LOWER_BOUND):
        return replace(claim, field=cm.LICENSE_FIELD)
    facets = _facets(claim, found, ours=ours)
    changed_by = facets.change.tool if facets.change else None
    return replace(
        claim,
        field=cm.LICENSE_FIELD,
        value=_shown(licence),
        tool=claim.tool if changed_by is None else None,
        **facets._asdict(),
    )


def _claims_of(licence: RootLicence, key: str) -> tuple[cm.Claim, ...]:
    """The claims of *licence*, given under *key*, its own first; none when
    its value states no licence, which no element holds.

    Raises:
        pitloom.messages.CodedValueError: A claim a library caller gave
            breaks a rule, or is of another licence (``claim-invalid/entry``).
    """
    read = recorded_licence(licence.value)
    if read is None:
        return ()
    own, *beside = licence_claims(licence.entry, LICENCE_ARGUMENTS[key], key)
    written, spelt = _spelling(own, licence.value.strip(), read, key)
    ours = isinstance(licence.entry, ReadEntry)
    own = _with_value(own, read, _change(written, spelt), ours=ours)
    return caller_entry(own, *beside, of=key).claims


def _one_statement(first: cm.Claim, second: cm.Claim) -> bool:
    """Whether two claims are of one file or record, which agrees with
    itself: two keys of it are one source."""
    if first.source is None or second.source is None:
        return False
    return same_place(first.source, second.source)


def _agreed(claims: Sequence[cm.Claim]) -> cm.Claim:
    """The one claim of *claims*, of one licence: the first that states it,
    else the first, with each other source in ``agrees``. The rule by which
    any of them was chosen over another licence is said by it."""
    stands = next((c for c in claims if c.method != cm.MATCHED), claims[0])
    agrees = list(stands.agrees)
    met = [stands]
    for claim in claims:
        if any(_one_statement(claim, one) for one in met):
            continue
        met.append(claim)
        agrees += (one for one in agreeing_of(claim) if one not in agrees)
    rule = next((c.rule for c in (stands, *claims) if c.rule is not None), None)
    return replace(stands, agrees=tuple(agrees), rule=rule)


def _rules_of(record: cm.ConflictRecord | None) -> StandingRules | None:
    """The rules by which those in the declared slot of *record*, the
    package's conflict record, were chosen: that of the licence concluded is
    no rule of theirs."""
    if record is None:
        return None
    slot = cm.LICENSE_DECLARED_SLOT
    stands = tuple(one for one in record.candidates if one.slot == slot)
    return StandingRules(replace(record, candidates=stands))


def _ruled(
    claims: tuple[cm.Claim, ...], rules: StandingRules | None
) -> tuple[cm.Claim, ...]:
    """*claims*, of a licence declared, each with the one of *rules* it was
    chosen by, if any."""
    if rules is None or not claims:
        return claims
    entry = rules.named_in(claims_entry(held=claims))
    return entry.claims if isinstance(entry, ClaimEntry) else claims


def _declared(
    licences: Iterable[RootLicence], record: cm.ConflictRecord | None
) -> list[cm.Claim]:
    """The claims of the *licences* declared, one for each value, then what
    was stated beside each that says less (``BSD License``) or has no value."""
    by_value: dict[str, list[cm.Claim]] = {}
    beside: list[cm.Claim] = []
    rules = _rules_of(record)
    for licence in licences:
        for place, claim in enumerate(_ruled(_claims_of(licence, DECLARED_KEY), rules)):
            if place == 0 and claim.value is not None:
                by_value.setdefault(claim.value, []).append(claim)
            elif claim not in beside:
                beside.append(claim)
    return [*map(_agreed, by_value.values()), *beside]


def _say_unversioned(claims: Iterable[cm.Claim]) -> None:
    """One ``WARNING:`` when one of *claims* names LicenseID with no version,
    and its version cannot be read: not for a library caller who names the
    tool alone."""
    if licenseid_version() is not None:
        return
    for claim in claims:
        for tool in (claim.tool, *(one.tool for one in claim.agrees)):
            if tool is not None and not names_version(tool):
                once = f"tool-version|{tool}"
                found = TOOL_VERSION_UNREADABLE
                emit(log, found, logging.WARNING, once=once, module=tool)


def package_licence_entry(licences: RootLicences) -> ClaimEntry | None:
    """The ``license`` entry of the package of *licences* (see the module),
    one that its conflict record says was chosen with that rule; ``None``
    when it has none.

    Raises:
        pitloom.messages.CodedValueError: A claim a library caller gave for a
            licence breaks a rule, or is of another (``claim-invalid/entry``).
    """
    claims = _declared(licences.declared, licences.record)
    if licences.concluded is not None:
        claims += _claims_of(licences.concluded, CONCLUDED_KEY)
    if not claims:
        return None
    _say_unversioned(claims)
    return claims_entry(*claims)


def with_licence_claims(
    entries: dict[str, str], licences: RootLicences
) -> dict[str, str]:
    """*entries*, a package's, with that of its *licences* as the field
    ``license``; no other entry of a licence, which the SBOM then does not
    hold (``Source: LICENSE`` of a file that states none)."""
    given = (DECLARED_KEY, CONCLUDED_KEY)
    held = {key: text for key, text in entries.items() if key not in given}
    entry = package_licence_entry(licences)
    if entry is not None:
        held[DECLARED_KEY] = entry
    return held


def _finder(
    stated: Sequence[tuple[str, ClassifiedLicense]],
) -> Callable[[str], Collection[int]]:
    """What finds, for the value of a claim, the places in *stated* it is of,
    as :func:`_is_of` compares them, by a key: a card can list thousands, each
    with its claim. The very text a claim gives comes first: a classifier and
    its name are one licence by that comparison."""
    written: dict[str, list[int]] = {}
    shown: dict[str, list[int]] = {}
    known: dict[str | None, list[int]] = {}
    for at, (text, licence) in enumerate(stated):
        written.setdefault(text, []).append(at)
        shown.setdefault(_shown(licence), []).append(at)
        known.setdefault(licence_identity(licence.value), []).append(at)

    def find(given: str) -> Collection[int]:
        return written.get(given) or {
            *shown.get(given, ()),
            *known.get(licence_identity(given), ()),
        }

    return find


def _shared_out(
    claims: tuple[cm.Claim, ...], values: Iterable[str]
) -> tuple[RootLicence, ...]:
    """*claims*, the entry of a source that lists the licences *values*, each
    with the licence of its value; one with no value with every licence. A
    licence none of them is of is a library caller's word.

    Raises:
        pitloom.messages.CodedValueError: The value of a claim is none of
            *values* (``claim-invalid/entry``).
    """
    read = [(value, recorded_licence(value)) for value in values]
    stated = [(value, licence) for value, licence in read if licence is not None]
    places_of = _finder(stated)
    claims_of: list[list[cm.Claim]] = [[] for _ in stated]
    for claim in claims:
        places: Collection[int] = range(len(stated))
        if claim.value is not None:
            places = places_of(claim.value)
            if not places:
                listed = ", ".join(licence.value for _, licence in stated)
                raise contradicting_entry(cm.LICENSE_FIELD, claim, listed)
        for at in places:
            claims_of[at].append(claim)
    found: list[RootLicence] = []
    for (value, _), own in zip(stated, claims_of, strict=True):
        if not own and called_by_script():
            own = [*licence_claims("", cm.LICENSE_FIELD)]
        found += (RootLicence(value, claims_entry(held=(one,))) for one in own)
    return tuple(found)


def stated_licences(
    entries: Mapping[str, str],
    licence: str | None,
    further: FurtherLicences | None = None,
    beside: BesideLicences | None = None,
) -> tuple[RootLicence, ...]:
    """The licence *licence* of an element whose provenance is *entries*, then
    those *further* its source lists, each with its own claims of the entry
    ``license`` (:func:`_shared_out`; the library caller's when there is none),
    and those *beside* that another source states, with that one's.

    Raises:
        pitloom.messages.CodedValueError: As :func:`package_licence_entry`.
    """
    if not licence or not (licence.strip() or further):
        return ()
    claims = licence_claims(entries.get(cm.LICENSE_FIELD, ""), cm.LICENSE_FIELD)
    if further:
        stated = _shared_out(claims, (licence, *further.texts))
    else:
        stated = (RootLicence(licence, claims_entry(held=claims)),)
    if beside:
        stated += tuple(
            RootLicence(text, claims_entry(held=(claim,)))
            for text, claim in beside.differing_claims
        )
    return stated


def with_stated_licences(
    entries: dict[str, str],
    licence: str | None,
    further: FurtherLicences | None = None,
) -> dict[str, str]:
    """*entries*, of a dataset or a file, with a claim for each
    licence its element declares, *licence* then those *further* its source
    lists, in the one entry ``license``: the claims that entry has, with the
    values the SBOM records, of several licences each with its own
    (:func:`_shared_out`). Every reader records where a licence is from, so
    no entry is that of a library caller, who gave the licence as
    ``license``. No claim is made up when it has no entry and no
    caller's script can be told, and none is left when it states no licence.

    Raises:
        pitloom.messages.CodedValueError: As :func:`package_licence_entry`.
    """
    if not licence or not (licence.strip() or further):
        return with_licence_claims(entries, RootLicences())
    entry = entries.get(cm.LICENSE_FIELD, "")
    if not (entry.strip() or called_by_script()):
        return entries
    stated = stated_licences(entries, licence, further)
    return with_licence_claims(entries, RootLicences(stated))
