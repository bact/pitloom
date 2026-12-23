# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A bundled library, found among a distribution's files.

See also: :mod:`pitloom.extract.binary` (the finder),
:mod:`pitloom.assemble.spdx3.deps_phantom` (the writer).
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["PhantomDependency"]


@dataclass
class PhantomDependency:
    """A bundled binary dependency not tracked by normal package metadata.

    Examples include bundled shared libraries (.so, .dll, .dylib) inside wheels
    and pre-compiled extension modules (.pyd) that link to external C/C++ libraries.

    Attributes:
        name: Name of the binary dependency (e.g., 'libz', 'openssl').
        file_path: Canonical path to the binary inside the distribution/wheel.
        digest_sha256: Hex-encoded SHA-256 digest of the binary file contents.
        digest_sha512: Hex-encoded SHA-512 digest of the same contents.
        digest_stated: Whether *digest_sha256* is the ``oid`` a Git LFS
            pointer states, not a digest of bytes read
            (:attr:`~pitloom.core.project.ProjectFile.stand_in_pointer`).
        version: Inferred version of the binary, if any.
        vendored: Whether it was found in a directory a vendoring tool
            writes (``<package>.libs/``, ``.dylibs/``), not only by its
            suffix.
    """

    name: str
    file_path: str
    digest_sha256: str | None = None
    digest_sha512: str | None = None
    version: str | None = None
    vendored: bool = False
    digest_stated: bool = False
