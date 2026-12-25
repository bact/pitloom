# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The hash of the wheel or sdist a main package was read from: the SHA-256
of the archive file, in the package's ``verifiedUsing``, and its
``verified_using`` claims.

A wheel's package holds two SHA-256 ``Hash`` objects: the Merkle root over
the payload files, first, and the archive's. Each has a comment saying what
it is of, the root's claim says ``merkle-root`` and the archive's names its
digest in ``Value``. The root stays first, as a merge matches a package by
its first SHA-256 (:func:`pitloom.export.hashes.sha256_of`): an sdist's package
unifies with the dependency a lock file names by that hash, a wheel's does not.

Only the SBOM of a download has this hash. One Pitloom writes into the wheel
it describes must not: the write changes the file.

See also: :mod:`pitloom.assemble.spdx3._document_main_package` (the root),
:mod:`pitloom.assemble.spdx3.provenance_acquisition` (the other claims of a
download).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core import claim as cm
from pitloom.core.evidence import VERIFIED_USING_FIELD
from pitloom.core.file_hash import HexDigests, hashes_text
from pitloom.core.legacy_entry import claims_entry
from pitloom.export.spdx3_json import sha256_hash

__all__ = ["ARCHIVE_HASH_COMMENT", "add_archive_hash", "archive_hash_entry"]

#: What tells the archive's hash from the Merkle root beside it.
ARCHIVE_HASH_COMMENT: Final = "SHA-256 of the archive file"


def add_archive_hash(package: spdx3.software_Package, sha256: str) -> None:
    """Add *sha256*, the digest of the archive *package* was read from,
    after the hash it has, if any."""
    held = list(package.verifiedUsing or ())
    package.verifiedUsing = [*held, sha256_hash(sha256, comment=ARCHIVE_HASH_COMMENT)]


def archive_hash_entry(
    filename: str, sha256: str, stated: cm.SourceRef | None = None
) -> str:
    """The ``verified_using`` entry of *sha256*, which Pitloom computed from
    the archive *filename*. *stated*: where another party's record holds the
    same digest, which *sha256* was checked against (the index computed it
    from the file it holds); its claim follows, and the first names it in
    ``Agrees``. ``None`` for a file no one vouches for, which no caller gives yet."""
    value = hashes_text(HexDigests(sha256).named())
    measured = cm.Claim(
        field=VERIFIED_USING_FIELD,
        source=cm.SourceRef(label=filename, kind=cm.KIND_ARTIFACT_CONTENT),
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=cm.TECHNIQUE_CONTENT_HASH,
        basis=cm.MEASURED,
        value=value,
    )
    if stated is None:
        return claims_entry(measured)
    relayed = cm.Claim(
        field=VERIFIED_USING_FIELD,
        source=stated,
        asserter=cm.OTHER_PARTY,
        basis=cm.DETECTED,
        value=value,
    )
    agreeing = cm.Agreeing(
        source=stated.label,
        kind=stated.kind,
        asserter=relayed.asserter,
        basis=relayed.basis,
    )
    return claims_entry(replace(measured, agrees=(agreeing,)), relayed)
