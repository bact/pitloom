# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The basis of a value Pitloom derived: the weakest among its inputs.

``Method: derived`` says that Pitloom did the work; ``Basis`` says what
the value rests on (basis.md, "Who says the fact"). An input Pitloom read
or counted itself (the bytes hashed, the entries of an array, the rows of
a listing) is ``measured``; an input the artefact states and Pitloom took
as it is (a tensor's shape, a header's count, a code) is ``declared``. A
value derived from several inputs is no stronger than the weakest.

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
        pitloom.core.internal_error.InternalError: No input, or one whose
            basis is not of :data:`DERIVED_BASES`, ``None`` or another
            type too (each is a constant of the writer).
    """
    found = set(inputs)
    if found.issubset(DERIVED_BASES):
        for basis in reversed(DERIVED_BASES):  # the weakest first
            if basis in found:
                return basis
    # By its repr: an input may be of any type (a claim with no basis).
    named = sorted(map(repr, found))
    raise InternalError(f"a derived value rests on no such inputs: {named}")
