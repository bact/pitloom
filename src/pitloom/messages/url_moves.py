# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The family of the message reference page "Moved URLs"
(``url-moves`` in :data:`~pitloom.messages.TOPIC_TITLES`): its
entries and their lines.

See also: :mod:`pitloom.messages` (the mechanism) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._hub import (
    HUB_ID_CASE,
    HUB_ID_CASE_LINE,
    HUB_ID_MOVED,
    HUB_ID_MOVED_LINE,
)
from pitloom.messages._remote_fetch import ENDPOINT_LINE, ENDPOINT_MOVED
from pitloom.messages._url_moves import (
    DOWNGRADE_LINE,
    REDIRECT_LINE,
    URL_DOWNGRADED,
    URL_MOVED,
)

__all__ = [
    "DOWNGRADE_LINE",
    "ENDPOINT_LINE",
    "ENDPOINT_MOVED",
    "HUB_ID_CASE",
    "HUB_ID_CASE_LINE",
    "HUB_ID_MOVED",
    "HUB_ID_MOVED_LINE",
    "REDIRECT_LINE",
    "URL_DOWNGRADED",
    "URL_MOVED",
]
