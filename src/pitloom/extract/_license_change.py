# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a recorded licence value differs from what was written, as the
change facets of its claim.

:func:`value_change` turns LicenseID's reading of a value
(:class:`~pitloom.extract._license_resolve.DeclaredResolution`, the answer
that made the value: no second lookup) into the facets a claim holds
(:class:`ValueChange`).

See also: :mod:`pitloom.assemble.spdx3._license_package_claims` (which writes
them in the claim of a licence).
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Sequence
from typing import Final, NamedTuple

from licenseid.resolvertypes import LEXICAL_KINDS

from pitloom.core import claim as cm
from pitloom.core.claim.numbered_keys import NumberedValues
from pitloom.extract._license_resolve import DeclaredResolution, ResolvedOperand

__all__ = [
    "ValueChange",
    "value_change",
]


class ValueChange(NamedTuple):
    """The facets of a claim that say how its value was rewritten: the
    *change* steps (``None`` for a value recorded as written), the
    *superseded* ids, and the values of ``Resolution-<n>`` and
    ``Expansion-<n>`` (*resolutions*, *expansions*), each with its number
    *n*.
    A :class:`pitloom.core.claim.Claim` holds the same four."""

    change: cm.ChangeSteps | None = None
    superseded: str | None = None
    resolutions: NumberedValues = ()
    expansions: NumberedValues = ()


#: The steps that no claim lists: another case of the letters, or another
#: order. Each other step of a licence LicenseID decided is listed, those it
#: classes as form too (``trailing_name``: the ``(MIT)`` of ``MIT License
#: (MIT)``).
_UNLISTED: Final = frozenset({"id_case", "operator_case", "reorder"})

#: The steps that leave words out: the value as written says more than the one
#: recorded, so they are no matter of form.
_LEAVE_OUT: Final = frozenset({"trailing_name", "trove_path"})

#: The separator of the deprecated ids of one value.
_SEVERAL: Final = "; "


def _superseded(resolved: DeclaredResolution) -> str | None:
    """The deprecated ids of *resolved* whose successors are ambiguous, in
    its order; ``None`` when it has none."""
    if not resolved.deprecated:
        return None
    return _SEVERAL.join(resolved.deprecated)


def _drops_invisible(written: str, value: str) -> bool:
    """Whether *written* has a character that shows nothing (Unicode category
    ``Cf``: a zero-width space, a soft hyphen) and *value* has not: the
    format does not call the two equal, as it does for blank space."""
    return any(c not in value and unicodedata.category(c) == "Cf" for c in written)


def _is_reread(operand: ResolvedOperand) -> bool:
    """Whether LicenseID decided *operand* beyond its form, or left out words
    of it (``MIT (MIT License)``)."""
    return operand.decided or not _LEAVE_OUT.isdisjoint(operand.steps)


def _decided_kinds(operand: ResolvedOperand) -> tuple[str, ...]:
    """The kinds of the steps by which LicenseID read *operand*, case and
    order (:data:`_UNLISTED`) left out; its category when it names no other;
    none for one of which only the form differs (:func:`_is_reread`)."""
    if not _is_reread(operand):
        return ()
    kinds = tuple(kind for kind in operand.steps if kind not in _UNLISTED)
    return kinds or (operand.category,)


def _is_decided(resolved: DeclaredResolution) -> bool:
    """Whether a step of *resolved*, of the whole, of an operand or of a sign
    between two, is beyond form or left words out. The category of the whole
    does not tell: that of a deprecated id kept as written outweighs a sign or
    a new name."""
    return (
        resolved.decided
        or any(map(_is_reread, resolved.operands))
        or any(kind not in LEXICAL_KINDS for kind in resolved.steps)
    )


def _steps(
    operands: Sequence[ResolvedOperand],
    kinds_of: Callable[[ResolvedOperand], tuple[str, ...]],
) -> NumberedValues:
    """``<written> -> <expression> (<kinds>)`` for each of *operands* that
    has *kinds_of* it, with its place as written, from 1."""
    return tuple(
        (place, f"{operand.written} -> {operand.expression} ({', '.join(kinds)})")
        for place, operand in enumerate(operands, start=1)
        if (kinds := kinds_of(operand))
    )


def value_change(
    written: str, value: str, resolved: DeclaredResolution, tool: str | None = None
) -> ValueChange:
    """The facets of *value*, read from *written* as *resolved* says:
    ``respelled`` when LicenseID decided the whole, an operand or a sign
    between two (``GPL-2.0/MIT``) beyond form, or left out words or an
    invisible character, ``expanded`` for a
    qualifier, each with *written* and the tool (*tool*, else the
    resolver's own); ``form`` alone, with no written value, when only the
    form differs; no change when *written* is *value*. Each operand
    LicenseID re-read is the ``Resolution-<n>`` of its place in *written*,
    each with a qualifier the ``Expansion-<n>`` (:func:`_steps`)."""
    kinds: tuple[cm.ChangeKind, ...] = ()
    if _is_decided(resolved) or _drops_invisible(written, value):
        kinds += (cm.CHANGE_RESPELLED,)
    if resolved.expansions:
        kinds += (cm.CHANGE_EXPANDED,)
    superseded = _superseded(resolved)
    if not kinds:
        if written == value:
            return ValueChange(superseded=superseded)
        return ValueChange(cm.ChangeSteps(kinds=(cm.CHANGE_FORM,)), superseded)
    if tool is None:
        tool = resolved.tool
    change = cm.ChangeSteps(written=written, kinds=kinds, tool=tool)
    return ValueChange(
        change,
        superseded,
        _steps(resolved.operands, _decided_kinds),
        _steps(resolved.operands, lambda operand: operand.expansions),
    )
