# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``LicenseRef-`` that names a licence text of no listed licence.

See also: :mod:`pitloom.assemble.spdx3._license_elements` (its element).
"""

from __future__ import annotations

import hashlib
from typing import Final

__all__ = ["TEXT_REF_PREFIX", "text_ref"]

#: Prefix of the ``LicenseRef-`` a text's wrapping expression is named by.
TEXT_REF_PREFIX: Final = "LicenseRef-loom-text-"


def text_ref(text: str) -> str:
    """The ``LicenseRef-`` naming *text* (stripped): the first 16 hex digits
    (64 bits) of its SHA-256, unique within one document in practice (about
    3 in 10^14 that two of 1,000 different texts share one)."""
    digest = hashlib.sha256(text.strip().encode("utf-8")).hexdigest()
    return TEXT_REF_PREFIX + digest[:16]
