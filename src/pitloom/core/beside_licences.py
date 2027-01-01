# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a second source of a model states of its licence, where it differs
from the first's: a model card beside a model file.

See also: :mod:`pitloom.extract._model_licence_conflict` (when two differ, and
the conflict record of both).
"""

from __future__ import annotations

from dataclasses import dataclass

from pitloom.core.claim import Claim
from pitloom.core.dataset_metadata import SEVERAL_LICENCES_COMMENT

__all__ = ["BesideLicences"]


@dataclass(frozen=True)
class BesideLicences:
    """The licences a second source states, one at least the first does not."""

    #: Each licence text of the source, in its order, with the claim of the
    #: source for it, which has no value.
    stated: tuple[tuple[str, Claim], ...]
    #: Those of :attr:`texts` that the first source does not state.
    differing: tuple[str, ...]
    #: The source, as :data:`SEVERAL_LICENCES_COMMENT` names it.
    lister: str

    @property
    def texts(self) -> tuple[str, ...]:
        """Each licence text of the source, in its order."""
        return tuple(text for text, _ in self.stated)

    @property
    def differing_claims(self) -> tuple[tuple[str, Claim], ...]:
        """Each of :attr:`differing` with its claim."""
        own = dict(self.stated)
        return tuple((text, own[text]) for text in self.differing)

    @property
    def comment(self) -> str | None:
        """The note that the source does not say how its licences combine;
        ``None`` when it states one."""
        several = len(self.texts) > 1
        return SEVERAL_LICENCES_COMMENT % self.lister if several else None
