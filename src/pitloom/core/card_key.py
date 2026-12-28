# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What tells one card, or another file of a model, from another in the key of a
line said once for each.

See also: :func:`pitloom.logging_config.log_once` (the keys).
"""

from __future__ import annotations

import os

__all__ = ["card_key"]


def card_key(card: str) -> str:
    """The key of *card*, a file's path or a Hub page's address: the
    absolute path, so that one relative path in two current directories is
    two cards; an address as it is. For a key only, never a line or an SBOM."""
    if "://" in card:
        return card
    return os.path.normcase(os.path.abspath(card))
