# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""HTTP statuses every remote route reads the same way.

Standard library only, no Pitloom import, so any route can import it
without a cycle.

See also: :mod:`pitloom.extract.remote._hub_api` and
:mod:`pitloom.extract.remote.authors_file` (the readers).
"""

from __future__ import annotations

from typing import Final

__all__ = ["DENIED_STATUSES"]

#: The statuses of a request refused for want of access (reason
#: ``access-denied``).
DENIED_STATUSES: Final = frozenset({401, 403})
