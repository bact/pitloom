# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The list ``agrees`` of a claim record, for a caller outside the
package: its key, the closed vocabulary of each key of an entry and
:func:`sound_agrees`, which leaves out the entries that break a rule.

See also: :mod:`pitloom.core.claim._agrees` (the code) and
:class:`pitloom.core.claim.Agreeing` (an entry).
"""

from __future__ import annotations

from pitloom.core.claim._agrees import AGREES_KEY, AGREES_VOCABULARIES
from pitloom.core.claim._check import sound_agrees

__all__ = ["AGREES_KEY", "AGREES_VOCABULARIES", "sound_agrees"]
