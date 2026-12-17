# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The basis of a value Pitloom derived: the weakest among its inputs.

``Method: derived`` says that Pitloom did the work; ``Basis`` says what
the value rests on (basis.md, "Who says the fact"). An input Pitloom read
or counted itself (the bytes hashed, the entries of an array, the rows of
a listing) is ``measured``; an input the artefact states and Pitloom took
as it is (a tensor's shape, a stored code, a packed integer) is
``declared``. A value derived from several inputs is no stronger than the
weakest. A stated count taken as it is, with nothing computed, is not
derived: it is the originator's (``stated-count``).

See also: :mod:`pitloom.core.claim._check` (the pairs a claim may have).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from pitloom.core.claim._vocab import DECLARED, MEASURED, Basis
from pitloom.core.internal_error import InternalError

__all__ = ["DERIVED_BASES", "derived_basis"]

#: The bases a derived value may have, the strongest first.
DERIVED_BASES: Final[tuple[Basis, ...]] = (MEASURED, DECLARED)


def derived_basis(inputs: Iterable[str]) -> Basis:
    """The basis of a value derived from *inputs*, the basis of each thing
    the derivation took: the weakest of them, so ``measured`` only when
    Pitloom read every one itself.

    Raises:
        pitloom.core.internal_error.InternalError: No input, one that is
            not a basis of :data:`DERIVED_BASES` (a value of any type,
            hashable or not), or *inputs* not a collection of them
            (``None``, a bare word): each is a constant of the writer.
    """
    given: object = inputs
    if isinstance(given, (str, bytes)) or not isinstance(given, Iterable):
        raise InternalError(f"a derived value rests on no such inputs: {given!r}")
    found: list[object] = list(given)
    if found and all(one in DERIVED_BASES for one in found):
        # The weakest first.
        return next(basis for basis in reversed(DERIVED_BASES) if basis in found)
    # By its repr: an input may be of any type (a claim with no basis).
    named = sorted({repr(one) for one in found})
    raise InternalError(f"a derived value rests on no such inputs: {named}")
