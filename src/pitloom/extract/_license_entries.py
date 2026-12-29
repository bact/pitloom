# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claims of the licence readers, and their entries.

A licence reader names where it read the licence (:class:`LicenceOrigin`,
the source of the claim) and how: :func:`stated_claim` for an id or expression
the source states, :func:`matched_claim` for a licence text LicenseID matched.
Each is the originator's declaration. :func:`stated_licence_entry` and
:func:`matched_licence_entry` give the entry that keeps the claim
(:class:`~pitloom.core.claim.entry.ReadEntry`). The reading itself, and the
slot the licence is written in, stay the caller's.

See also: :mod:`pitloom.extract._license` and
:mod:`pitloom.assemble.spdx3._deps_license_files` (the readers),
:mod:`pitloom.extract._license_change` (how a value LicenseID rewrote was
changed) and :mod:`pitloom.extract._licenseid_tool` (the ``Tool`` of a match).
"""

from __future__ import annotations

from dataclasses import replace
from typing import NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ReadEntry, edited_entry
from pitloom.extract._licenseid_tool import licenseid_tool

__all__ = [
    "LicenceOrigin",
    "as_matched",
    "file_origin",
    "matched_claim",
    "matched_licence_entry",
    "stated_claim",
    "stated_licence_entry",
    "with_match",
]


class LicenceOrigin(NamedTuple):
    """Where a licence was read.

    Attributes:
        ref: The source of the claim.
        package: The distribution the source belongs to (a dependency's);
            ``None`` for the element's own.
        tool: The ``Tool`` of the stated claim: the build backend whose
            answer is the source (``hatchling 1.29.0``); ``None`` for none.
    """

    ref: cm.SourceRef
    package: str | None = None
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
        entry, as_matched if isinstance(entry, ReadEntry) else of_caller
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


def stated_licence_entry(origin: LicenceOrigin) -> ReadEntry:
    """The entry of :func:`stated_claim`."""
    return ReadEntry.of((stated_claim(origin),))


def matched_licence_entry(origin: LicenceOrigin) -> ReadEntry:
    """The entry of :func:`matched_claim`."""
    return ReadEntry.of((matched_claim(origin),))
