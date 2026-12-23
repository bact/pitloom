# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A SHA-256 digest a lock or an index states for a package's artefact, and
where in it the digest is.

A package has several artefacts, one digest each; one is chosen
(:mod:`pitloom.extract.lock._hash_selection`) and its claim's ``Location``
names the entry used, never which ones were not (ruled 2026-12-09, Q3 of
wiring step 5; FG-20 of the format-gap ledger).

See also: :mod:`pitloom.core.lock_origin` (which lock it was).
"""

from __future__ import annotations

from typing import NamedTuple

__all__ = ["HashCandidate", "KeyPath", "LockedHash"]

#: The keys from a document's root to a value: a table's key as text, the
#: place in a list as the document has it, from 0.
KeyPath = tuple[str | int, ...]


class HashCandidate(NamedTuple):
    """One digest read, not yet checked or chosen.

    Attributes:
        file: The artefact's file name, ``None`` when the source names none.
        digest: The digest as the source states it, with no algorithm name.
        where: The keys to it.
    """

    file: str | None
    digest: str
    where: KeyPath


class LockedHash(NamedTuple):
    """The digest a lock file gives a package.

    Attributes:
        digest: The hex SHA-256, lowercase.
        location: Where in the lock file it is, in the notation of its
            format; ``None`` when a library caller gave none.
    """

    digest: str
    location: str | None = None
