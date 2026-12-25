# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""HTTP statuses every remote route reads the same way.

Standard library only, no Pitloom import, so any route can import it
without a cycle.

See also: :mod:`pitloom.extract.remote._hub_api`,
:mod:`pitloom.extract.remote._http_errors` and
:mod:`pitloom.extract._extract_utils` (the readers).
"""

from __future__ import annotations

import urllib.error
from typing import Final

__all__ = ["DENIED_STATUSES", "is_denied"]

#: The statuses of a request refused for want of access (reason
#: ``access-denied``).
DENIED_STATUSES: Final = frozenset({401, 403})


def is_denied(failure: object) -> bool:
    """Whether *failure*, what a request raised, is an answer whose status
    is in :data:`DENIED_STATUSES`: a :class:`urllib.error.HTTPError`, or an
    error holding its ``response`` (``huggingface_hub``'s)."""
    status = getattr(getattr(failure, "response", None), "status_code", None)
    if isinstance(failure, urllib.error.HTTPError):
        status = failure.code
    return isinstance(status, int) and status in DENIED_STATUSES
