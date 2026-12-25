# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Typed licence claims written as today's licence provenance entries.

A licence entry holds keys no other entry has: ``Rule``, ``Tool``,
``Normalized-From``, ``Resolution-<n>``, ``Expansion-<n>`` and
``Deprecated-License-Id``, and a dependency's licence file is written as
``File`` after ``Package`` under the label of its metadata record.
:func:`legacy_licence_entry` prints a licence claim in that form, the
parts its facets cannot give back taken from a :class:`LicenceForm`;
:func:`legacy_change_notes` prints the keys of a value LicenseID rewrote
alone, for the writer that appends them to an entry made elsewhere.

See also: :mod:`pitloom.core.legacy_entry` (the printer of every other
area, whose checks are used here) and
:mod:`pitloom.extract._license_entries` (the licence writers' claims).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.numbered_keys import numbered
from pitloom.core.legacy_entry import LegacyForm, NoField, legacy_claim_source
from pitloom.core.provenance import provenance_segment, provenance_source

__all__ = [
    "RESOLUTION_METHOD",
    "ChangeFacets",
    "LicenceForm",
    "legacy_change_notes",
    "legacy_licence_entry",
    "legacy_tool_text",
    "with_segments",
]

#: The old ``Method`` word of a value LicenseID re-spelt, written before
#: its ``Resolution-<n>`` keys.
RESOLUTION_METHOD: Final = "licenseid_resolution"


def legacy_tool_text(tool: str) -> str:
    """*tool*, a claim's ``Tool`` in the space form
    (:func:`pitloom.core.installed_tool.versioned_tool`:
    ``licenseid 0.10.5``), as today's licence entry writes it:
    ``<name>==<version>``, split at the first space; a tool with no
    version (no space) as it is."""
    name, space, found = tool.partition(" ")
    if not space:
        return tool
    return f"{name}=={found}"


@dataclass(frozen=True)
class LicenceForm:
    """The parts of today's licence entry a claim's facets do not give back.

    Attributes:
        method: The old ``Method`` word (``licenseid_detection``); ``None``
            for no ``Method`` segment.
        field: The old ``Field`` text, as
            :attr:`pitloom.core.legacy_entry.LegacyForm.field`.
        rule: The old ``Rule`` word (``single-text``, ``stated-in-file``),
            the rule of the reading that decided; ``None`` for no ``Rule``
            segment.
        source: The old ``Source`` label where the entry names its source
            another way than the claim (``installed metadata`` for a
            dependency's licence file, the file a ``file`` table names);
            ``None`` for the claim's label. No container is then written.
        file: The old ``File`` text written after ``Package`` (a
            dependency's licence file, by its ``RECORD`` entry); ``None``
            for none.
        normalized_from: The old ``Normalized-From`` text where the claim's
            change holds no written value (a change of form only, a
            placeholder, a matched text); ``None`` for the change's.
        tool: The old ``Tool`` text of a change of form only, which the
            claim's change does not hold; ``None`` for the change's.
        tool_written: Whether the claim's own ``Tool`` is written: false
            for a tool today's entry leaves out (a match's whose version
            could not be read; a stated claim's build backend).
    """

    method: str | None = None
    field: str | NoField | None = None
    rule: str | None = None
    source: str | None = None
    file: str | None = None
    normalized_from: str | None = None
    tool: str | None = None
    tool_written: bool = True


class ChangeFacets(NamedTuple):
    """The facets of a claim that say how its value was rewritten: the
    *change* steps (``None`` for a value recorded as written), the
    *superseded* ids, and the values of ``Resolution-<n>`` and
    ``Expansion-<n>`` (*resolutions*, *expansions*), each at its place *n*,
    empty for a number not used.
    A :class:`pitloom.core.claim.Claim` holds the same four."""

    change: cm.ChangeSteps | None = None
    superseded: str | None = None
    resolutions: tuple[str, ...] = ()
    expansions: tuple[str, ...] = ()


def _numbered(notes: str, key: str, values: tuple[str, ...]) -> str:
    """*notes* with ``<key>-<n>`` for each of *values* that is not empty."""
    for name, value in numbered(key, values):
        notes = provenance_segment(notes, name, value)
    return notes


def legacy_change_notes(changed: ChangeFacets, form: LicenceForm) -> str:
    """The keys of today's entry that say how a licence value was
    rewritten, each led by ``" | "``, in today's order: ``Normalized-From``
    (the change's written value, else *form*'s), ``Method:
    licenseid_resolution`` and ``Resolution-<n>`` (when *changed* has
    resolutions), ``Expansion-<n>``, ``Tool`` (the change's, else *form*'s)
    and ``Deprecated-License-Id`` (the superseded ids). Empty when
    *changed* and *form* hold none of them."""
    written, tool = form.normalized_from, form.tool
    change = changed.change
    if change is not None and change.written is not None:
        written = change.written
    if change is not None and change.tool is not None:
        tool = change.tool
    notes = ""
    if written is not None:
        notes = provenance_segment(notes, "Normalized-From", written)
    if changed.resolutions:
        notes = provenance_segment(notes, "Method", RESOLUTION_METHOD)
        notes = _numbered(notes, "Resolution", changed.resolutions)
    notes = _numbered(notes, "Expansion", changed.expansions)
    if tool is not None:
        notes = provenance_segment(notes, "Tool", legacy_tool_text(tool))
    if changed.superseded is not None:
        notes = provenance_segment(notes, "Deprecated-License-Id", changed.superseded)
    return notes


def with_segments(base: str, segments: str) -> str:
    """*base*, a provenance string, with *segments*, each led by ``" | "``
    (:func:`legacy_change_notes`); the first leads the string when
    *base*, of a value whose origin was not recorded, is empty."""
    return base + segments if base else segments.removeprefix(" | ")


def _source_text(source: cm.SourceRef, form: LicenceForm) -> str:
    """The ``Source`` of the entry, with the claim's container as ``File``
    unless *form* gives the label."""
    if form.source is None:
        return provenance_source(source.label, file=source.container)
    return provenance_source(form.source)


def _field_text(source: cm.SourceRef, form: LicenceForm) -> str | None:
    """The ``Field`` text of the entry, ``None`` for no segment."""
    if isinstance(form.field, NoField):
        return None
    if form.field is None:
        return cm.location_text(source.location)
    return form.field


def legacy_licence_entry(claim: cm.Claim, form: LicenceForm) -> str:
    """*claim*, a licence claim, as today's provenance entry: ``Source``
    and ``File`` (the label and container, or *form*'s label alone),
    ``Package``, ``File`` (*form*'s), ``Field``, ``Method`` and ``Rule``
    (*form*'s), ``Tool`` (the claim's own, of a match, unless *form*
    leaves it out), then the keys of :func:`legacy_change_notes`; each
    present as *form* and the claim give it. A claim's value is not
    written: no licence entry has a ``Value``.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`pitloom.core.legacy_entry.legacy_claim_entry` (the claim
            breaks a rule, fits no legacy row of *form*'s ``Method``, or
            has no source).
    """
    source = legacy_claim_source(claim, LegacyForm(method=form.method))
    entry = _source_text(source, form)
    if claim.package is not None:
        entry = provenance_segment(entry, "Package", claim.package)
    if form.file is not None:
        entry = provenance_segment(entry, "File", form.file)
    field = _field_text(source, form)
    if field is not None:
        entry = provenance_segment(entry, "Field", field)
    if form.method is not None:
        entry = provenance_segment(entry, "Method", form.method)
    if form.rule is not None:
        entry = provenance_segment(entry, "Rule", form.rule)
    if claim.tool is not None and form.tool_written:
        entry = provenance_segment(entry, "Tool", legacy_tool_text(claim.tool))
    changed = ChangeFacets(
        claim.change, claim.superseded, claim.resolutions, claim.expansions
    )
    return entry + legacy_change_notes(changed, form)
