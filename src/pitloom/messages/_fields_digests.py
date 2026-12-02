# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The SHA-256 values a line names: the one a source declares, the one
measured from the bytes read and the one a Git LFS pointer states.

See also: :mod:`pitloom.messages._fields` (every field, these included).
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from pitloom.messages._field_type import Field

#: The SHA-256 fields.
DIGEST_FIELDS: Final[Mapping[str, Field]] = MappingProxyType(
    {
        "declared": Field(
            r"[0-9a-f]{64}", str, "<declared>", "the SHA-256 a source declares, in hex"
        ),
        "measured": Field(
            r"[0-9a-f]{64}", str, "<sha256>", "the SHA-256 of the bytes read, in hex"
        ),
        "oid": Field(
            r"[0-9a-f]{64}", str, "<oid>", "the SHA-256 the pointer states, in hex"
        ),
    }
)
