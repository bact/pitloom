# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence id and its variants: the bare id (``GPL-2.0``) beside its
``-only`` and ``-or-later`` forms, as LicenseID resolves them.

See also: :mod:`pitloom.extract._license_statement` (a statement, which
declares the bare id of a text that states no variant).
"""

from __future__ import annotations

from typing import Final

from pitloom.extract._license_resolve import shared_resolution

_ONLY: Final = "-only"
_OR_LATER: Final = "-or-later"


def variant_twins(licence_id: str) -> tuple[str, ...]:
    """The ``-only`` and ``-or-later`` forms *licence_id* is one of, by its
    suffix; none when it has neither suffix."""
    for suffix in (_ONLY, _OR_LATER):
        if licence_id.endswith(suffix):
            stem = licence_id[: -len(suffix)]
            return (stem + _ONLY, stem + _OR_LATER)
    return ()


def variant_candidates(expression: str) -> dict[str, tuple[str, ...]]:
    """Each bare id of *expression* (``GPL-2.0``: no ``-only``, no
    ``-or-later``) and the ids LicenseID says it may be, an addition
    (``WITH``) left out; empty when it has none or cannot be read."""
    found = shared_resolution(expression)
    if found is None or found["expression"] is None:
        return {}
    bare: dict[str, tuple[str, ...]] = {}
    for operand in found["operands"]:
        if operand["candidates"] and operand["expression"]:
            licence = operand["expression"].split(" WITH ", 1)[0]
            bare[licence] = tuple(
                c.split(" WITH ", 1)[0] for c in operand["candidates"]
            )
    return bare


def listed_id(licence_id: str) -> str:
    """The id that has the List text of *licence_id*: of a bare one (``GPL-2.0``),
    a variant's."""
    return next(iter(variant_candidates(licence_id).get(licence_id, ())), licence_id)


def bare_id(licence_id: str) -> str | None:
    """The id that names *licence_id* without its variant
    (``GPL-2.0-only`` -> ``GPL-2.0``), when LicenseID reads that id as one
    *licence_id* may be; ``None`` when there is none
    (``GFDL-1.3-invariants-only``, ``MIT``)."""
    twins = variant_twins(licence_id)
    if not twins:
        return None
    stem = twins[0][: -len(_ONLY)]
    return stem if licence_id in variant_candidates(stem).get(stem, ()) else None


def open_name(expression: str) -> str:
    """*expression*, one id LicenseID gave a text that leaves its variant
    open, as the text names it: the bare id (:func:`bare_id`), an addition
    (``WITH``) kept; itself when no bare id names it."""
    licence, with_, addition = expression.partition(" WITH ")
    return (bare_id(licence) or licence) + with_ + addition


def value_variant_stated(expression: str) -> bool | None:
    """LicenseID's ``variant_stated`` for a read *expression*: ``False``
    when an id of it is bare, ``True`` when one states ``-only`` or
    ``-or-later`` and none is bare, ``None`` when none has a variant."""
    if variant_candidates(expression):
        return False
    found = shared_resolution(expression)
    operands = found["operands"] if found is not None else []
    stated = any(
        variant_twins((operand["expression"] or "").split(" WITH ", 1)[0])
        for operand in operands
    )
    return True if stated else None


__all__ = [
    "bare_id",
    "listed_id",
    "open_name",
    "value_variant_stated",
    "variant_candidates",
    "variant_twins",
]
