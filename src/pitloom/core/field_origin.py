# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Where a value was stated -- a file and a field of it -- as typed facts,
and the provenance entry made from them.

A project-metadata writer builds a typed :class:`~pitloom.core.claim.Claim`
(:func:`stated_claim`) and writes it as today's entry through
:func:`~pitloom.core.legacy_entry.legacy_claim_entry` (:func:`stated_entry`). A
reader that needs the file or the field again reads them here, never back
out of the string.

See also: :mod:`pitloom.core.lock_origin` (the same for a lock source) and
:mod:`pitloom.core.legacy_entry`.
"""

from __future__ import annotations

import dataclasses
from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.legacy_entry import PLAIN_FORM, LegacyForm, legacy_claim_entry

__all__ = [
    "FieldOrigin",
    "field_provenance",
    "origin_source",
    "split_claim",
    "stated_claim",
    "stated_entry",
]

#: The registered technique of a text split into several values.
_LIST_SPLIT: Final = "list-split"


class FieldOrigin(NamedTuple):
    """The file and the field of it that state a value.

    Attributes:
        file: The file's name as provenance shows it (``"setup.cfg"``).
        field: The field's label (``"options.install_requires"``,
            ``"setup(install_requires=...)"``).
    """

    file: str
    field: str


def origin_source(
    origin: FieldOrigin, kind: cm.SourceKind = cm.KIND_MANIFEST
) -> cm.SourceRef:
    """*origin* as the source of a claim: its file, of the kind *kind*, and
    its field."""
    return cm.SourceRef(label=origin.file, kind=kind, location=origin.field)


def stated_claim(field: str, source: cm.SourceRef) -> cm.Claim:
    """The claim that *source* states the value of *field*: ``originator``,
    ``declared``, read (no method class written), no technique."""
    return cm.Claim(
        field=field, source=source, asserter=cm.ORIGINATOR, basis=cm.DECLARED
    )


def split_claim(claim: cm.Claim) -> cm.Claim:
    """*claim* for a value split into several (authors): ``parsed``,
    ``list-split``."""
    return dataclasses.replace(claim, method=cm.PARSED, technique=_LIST_SPLIT)


def stated_entry(
    field: str, source: cm.SourceRef, form: LegacyForm = PLAIN_FORM
) -> str:
    """:func:`stated_claim` written as today's entry, in *form*
    (``Source``, ``File`` for the container, ``Field`` for the location).

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`~pitloom.core.legacy_entry.legacy_claim_entry`.
    """
    return legacy_claim_entry(stated_claim(field, source), form)


def field_provenance(
    origin: FieldOrigin, field: str, kind: cm.SourceKind = cm.KIND_MANIFEST
) -> str:
    """The entry of *field* as *origin*, a file of the kind *kind*, states
    it: ``Source: <file> | Field: <field>``."""
    return stated_entry(field, origin_source(origin, kind))
