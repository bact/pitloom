# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of today's licence provenance writers, and their entries.

A licence writer names where it read the licence (:class:`LicenceOrigin`:
the source of the claim, and what today's entry calls it where that
differs) and how: :func:`stated_claim` for an id or expression the source
states, :func:`matched_claim` for a licence text LicenseID matched. Each
is the originator's declaration. :func:`stated_licence_entry` and
:func:`matched_licence_entry` print the claim as today's string, through
:func:`pitloom.core.legacy_licence_entry.legacy_licence_entry`. The
reading itself, and the slot the licence is written in, stay the
caller's.

See also: :mod:`pitloom.extract._license` and
:mod:`pitloom.assemble.spdx3._deps_license_files` (the writers),
:mod:`pitloom.extract._license_claims` (the claims of the typed reading,
not wired yet), :mod:`pitloom.extract._license_change` (the keys of a
value LicenseID rewrote) and :mod:`pitloom.extract._licenseid_tool` (the
``Tool`` of a match).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.entry import LegacyEntry, edited_entry
from pitloom.core.legacy_entry import NoField
from pitloom.core.legacy_licence_entry import LicenceForm, legacy_licence_entry
from pitloom.core.provenance import provenance_segment
from pitloom.extract._licenseid_tool import licenseid_tool, names_version, with_tool

__all__ = [
    "DETECTION_METHOD",
    "LicenceOrigin",
    "as_matched",
    "file_origin",
    "matched_claim",
    "matched_licence_entry",
    "stated_claim",
    "stated_licence_entry",
    "with_match",
]

#: The old ``Method`` word of a licence text LicenseID matched.
DETECTION_METHOD: Final = "licenseid_detection"


class LicenceOrigin(NamedTuple):
    """Where a licence was read.

    Attributes:
        ref: The source of the claim.
        package: The distribution the source belongs to (a dependency's);
            ``None`` for the element's own.
        label: Today's ``Source`` label where the entry names the source
            another way than *ref* (``installed metadata`` for a
            dependency's licence file, the file a ``file`` table names);
            ``None`` for *ref*'s label and container.
        file: Today's ``File`` text written after ``Package`` (a
            dependency's licence file, by its ``RECORD`` entry); ``None``
            for none.
        field: Today's ``Field`` text; ``None`` for *ref*'s location,
            :data:`pitloom.core.legacy_entry.NO_FIELD` for no segment.
        tool: The ``Tool`` of the stated claim: the build backend whose
            answer is the source (``hatchling 1.29.0``); ``None`` for none.
            Today's entry does not write it.
    """

    ref: cm.SourceRef
    package: str | None = None
    label: str | None = None
    file: str | None = None
    field: str | NoField | None = None
    tool: str | None = None


def file_origin(
    label: str, archive: str | None = None, *, field: str | None = None
) -> LicenceOrigin:
    """The origin of what *label*, a file of the element, holds: a
    ``package-file``, in the archive named *archive* when read from one,
    at the key *field* when the licence is a key of it."""
    return LicenceOrigin(
        cm.SourceRef(
            label=label, kind=cm.KIND_PACKAGE_FILE, location=field, container=archive
        )
    )


def stated_claim(origin: LicenceOrigin) -> cm.Claim:
    """The claim that *origin* states the licence: ``originator``,
    ``declared``, read (no method class written), *origin*'s tool."""
    return cm.Claim(
        field=cm.LICENSE_FIELD,
        source=origin.ref,
        package=origin.package,
        asserter=cm.ORIGINATOR,
        tool=origin.tool,
        basis=cm.DECLARED,
    )


def as_matched(claim: cm.Claim) -> cm.Claim:
    """*claim*, of a licence text, as ``matched`` by ``license-text`` with
    LicenseID as the tool (:func:`~pitloom.extract._licenseid_tool.\
licenseid_tool`)."""
    return replace(
        claim,
        method=cm.MATCHED,
        technique=cm.TECHNIQUE_LICENSE_TEXT,
        tool=licenseid_tool(),
    )


def with_match(entry: str, text: str) -> str:
    """*entry*, of the licence *text* in the metadata, with how it was read:
    matched by LicenseID (:func:`as_matched`). A library caller's claim that
    names its own method or tool, or that a match would make unsound (what
    the SBOM's author declares holds none), stays as given, but that a value
    that is *text* is left out: the value is the licence matched."""

    def of_caller(claim: cm.Claim) -> cm.Claim:
        return _matched_if_sound(_without_text(claim, text))

    return edited_entry(
        entry,
        as_matched if isinstance(entry, LegacyEntry) else of_caller,
        lambda today: with_tool(provenance_segment(today, "Method", DETECTION_METHOD)),
    )


def _without_text(claim: cm.Claim, text: str) -> cm.Claim:
    """*claim* with no value when its value is *text*, however folded."""
    if claim.value is None or claim.value.split() != text.split():
        return claim
    return replace(claim, value=None)


def _matched_if_sound(claim: cm.Claim) -> cm.Claim:
    if (claim.method, claim.technique, claim.tool) != (None, None, None):
        return claim
    matched = as_matched(claim)
    broken = {found.code for found in cm.claim_problems(claim)}
    added = {found.code for found in cm.claim_problems(matched)} - broken
    return claim if added else matched


def matched_claim(origin: LicenceOrigin) -> cm.Claim:
    """The claim that the text *origin* holds is the licence LicenseID
    matched it to: the element's own text, so ``originator`` and
    ``declared``, ``matched`` by ``license-text`` with the tool
    (:func:`~pitloom.extract._licenseid_tool.licenseid_tool`: its name
    alone when its version cannot be read)."""
    return as_matched(stated_claim(origin))


def _form(
    origin: LicenceOrigin,
    method: str | None,
    rule: str | None,
    tool_written: bool = True,
) -> LicenceForm:
    """Today's form of an entry read from *origin*."""
    return LicenceForm(
        method=method,
        field=origin.field,
        rule=rule,
        source=origin.label,
        file=origin.file,
        tool_written=tool_written,
    )


def _entry(claim: cm.Claim, form: LicenceForm) -> str:
    """*claim* as today's entry in *form*, keeping *claim*
    (:class:`~pitloom.core.claim.entry.LegacyEntry`); a plain string when
    *form* writes a rule, which the claim does not hold."""
    text = legacy_licence_entry(claim, form)
    return text if form.rule is not None else LegacyEntry.of(text, claim)


def stated_licence_entry(origin: LicenceOrigin, *, rule: str | None = None) -> str:
    """:func:`stated_claim` as today's entry: ``Source``, ``File``,
    ``Package``, ``Field``, then ``Rule`` (*rule*, the rule of the reading
    that decided) when given; no ``Tool`` (a build backend's, which
    today's entry leaves out).

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`pitloom.core.legacy_licence_entry.legacy_licence_entry`.
    """
    form = _form(origin, None, rule, tool_written=False)
    return _entry(stated_claim(origin), form)


def matched_licence_entry(origin: LicenceOrigin, *, rule: str | None = None) -> str:
    """:func:`matched_claim` as today's entry: the keys of
    :func:`stated_licence_entry`, ``Method: licenseid_detection`` before
    ``Rule``, then ``Tool``; no ``Tool`` when LicenseID's version cannot
    be read (:func:`~pitloom.extract._licenseid_tool.names_version`), as
    :func:`~pitloom.extract._licenseid_tool.with_tool` writes a string.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`pitloom.core.legacy_licence_entry.legacy_licence_entry`.
    """
    claim = matched_claim(origin)
    form = _form(origin, DETECTION_METHOD, rule, names_version(claim.tool))
    return _entry(claim, form)
