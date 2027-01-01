# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a line about a credential in an SBOM names: never a text that shows it.

See also: :mod:`pitloom.core.unshown` (why, and what shows a value),
:mod:`pitloom.export._spdx3_credentials._check` (its caller).
"""

from __future__ import annotations

from pitloom.core.unshown import UNSHOWN, bare
from pitloom.core.url_masking import find_url_credentials
from pitloom.export._spdx3_credentials._hit import holds_masks_alone, shows_token

__all__ = ["shown_or_hidden"]


def shown_or_hidden(shown: str, start: str, value: str) -> str:
    """*shown*, a masked text (a value, an element's id or a pointer, whole or
    cut to its start) of a line that says *value* holds a credential, when
    neither *start* (:func:`~pitloom.core.unshown.raw_start` of *value*), a
    part of an access token of *value*
    (:func:`~pitloom.export._spdx3_credentials._hit.shows_token`) nor a
    credential the detector finds is left in it; else
    :data:`~pitloom.core.unshown.UNSHOWN`. The time is linear."""
    if start in bare(shown) or shows_token(shown, value):
        return UNSHOWN
    left = find_url_credentials(shown, account=True, embedded=True)
    if any(not hit.weak for hit in left) and not holds_masks_alone(shown):
        return UNSHOWN
    return shown
