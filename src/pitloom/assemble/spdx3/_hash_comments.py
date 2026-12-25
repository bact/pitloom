# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a ``Hash`` of a main package says it is of, in its ``comment``: the
writer and the reader of each share the text.

See also: :mod:`pitloom.assemble.spdx3._document_main_package` (which writes
the root) and :mod:`pitloom.assemble.spdx3._fragments_hashes` (which compares
the digests of a merge by it).
"""

from __future__ import annotations

from typing import Final

__all__ = ["ARCHIVE_HASH_COMMENT", "PAYLOAD_ROOT_COMMENT"]

#: The hash of the wheel or sdist the package was read from.
ARCHIVE_HASH_COMMENT: Final = "SHA-256 of the archive file"
#: The Merkle root over the package's files.
PAYLOAD_ROOT_COMMENT: Final = (
    "SHA-256 Merkle root over the payload files; not a hash of a single artifact"
)
