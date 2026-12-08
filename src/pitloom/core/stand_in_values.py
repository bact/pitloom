# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The values Pitloom writes where a format wants one and no source gives
it (stand-ins), spelt once.

A stand-in is no claim: no source, asserter or basis. The claim model
marks it by a ``stand-in-`` technique
(:class:`pitloom.core.claim.StandIn`); nothing writes that mark yet.

See also: :data:`pitloom.core.document.UNKNOWN_NAME` (the name of an
archive that states none).
"""

from __future__ import annotations

from typing import Final

__all__ = ["UNKNOWN_VERSION"]

#: The version written for a package no source gives one, and read back
#: as "no version" (``stand-in-version``). The document id's own input
#: ``"unknown"`` (:func:`pitloom.core.document.document_uuid`) is apart:
#: it stays when this value goes.
UNKNOWN_VERSION: Final = "unknown"
