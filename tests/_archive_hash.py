# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The SHA-256 of a wheel or sdist in the SBOM of it, for a test that compares
the SBOMs of two files of the same content but other bytes."""

from __future__ import annotations

import hashlib
from pathlib import Path


def without_archive_hash(sbom: str, archive: Path) -> str:
    """*sbom*, which must state the SHA-256 of *archive*, with a word for it."""
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    assert digest in sbom
    return sbom.replace(digest, "<archive>")
