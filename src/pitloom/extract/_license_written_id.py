# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether a short value has the look of an SPDX id, of a choice of them or of an
expression, before LicenseID is asked.

See also: :mod:`pitloom.extract._license_detect` (the files such a value is in).
"""

from __future__ import annotations

import re

from pitloom.core.license_text_ref import is_plain_text
from pitloom.extract._license_resolve import resolve_value

# Heuristic: single-token SPDX License IDs and expressions like "GPL-3.0-or-later"
_SPDX_LICENSE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.\-+]*$")


def looks_like_license_id(value: str) -> bool:
    """Return True when *value* looks like a bare SPDX License ID, not licence text."""
    stripped = value.strip()
    return bool(
        stripped
        and "\n" not in stripped
        and len(stripped) < 100
        and _SPDX_LICENSE_ID_RE.match(stripped)
    )


#: The start of an address or a path, whose last part may be an id
#: (``https:``, ``spdx.org/``, ``./``, ``LICENSES/``); not ``Apache-2.0/``.
LOCATION_RE = re.compile(
    r"[a-z][a-z0-9+.-]*:|(?:[\w-]+\.)+[a-z]{2,}/|\.{0,2}/|licen[cs]es?/",
    re.IGNORECASE,
)


def choices_of(value: str) -> list[str]:
    """The ids of *value* when it is a choice written with ``/``
    (``MIT/Apache-2.0``), as LicenseID reads it; else *value* alone (an
    address, ``N/A``)."""
    ids = [part.strip() for part in value.split("/")]
    if (
        len(ids) > 1
        and not LOCATION_RE.match(value)
        and all(map(looks_like_license_id, ids))
        and resolve_value(value) is not None
    ):
        return ids
    return [value]


# Detects compound SPDX expressions: "MIT OR Apache-2.0", "GPL-2.0 WITH ..."
_SPDX_LICENSE_EXPR_KEYWORDS_RE = re.compile(r"\s+(OR|AND|WITH)\s+", re.IGNORECASE)


def looks_like_license_expression(value: str) -> bool:
    """Return True when *value* looks like a compound SPDX License Expression."""
    stripped = value.strip()
    if "\n" in stripped or len(stripped) > 200 or not is_plain_text(stripped):
        return False
    return bool(_SPDX_LICENSE_EXPR_KEYWORDS_RE.search(stripped))
