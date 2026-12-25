# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Heuristics for extracting phantom dependencies from Python wheels."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Final

from pitloom.core.phantom_dependency import PhantomDependency
from pitloom.core.project import ProjectFile

#: A shared library's file name: what stands before the suffix, which an ELF
#: library may follow with its ABI version (``libgfortran.so.5.0.0``,
#: ``libcrypto.so.1.0.2k``). A Windows name is read in any case. A ``.pyd`` is a
#: Windows extension module.
_LIBRARY_RE: Final = re.compile(
    r"(?P<stem>.+)(?:\.so(?P<abi>(?:\.[0-9]+[a-z]?)*)|\.dylib|\.(?i:dll))"
)
#: How the name of an extension module ends: the tag of the interpreter or
#: of the stable ABI (PEP 3149, ``_rust.abi3.so``, ``x.pypy311-pp73-....so``),
#: then ``.so`` alone: ``libpyside6.abi3.so.6.8`` is a library.
_MODULE_RE: Final = re.compile(r".+\.(?:cpython-|abi3|pypy[0-9]|graalpy)[^.]*\.so")


def _library_name(filename: str) -> str | None:
    """The name of the shared library the file *filename* is by its name: its
    last part less the suffix, but whole (an ELF ``SONAME``, as a rule) when it
    ends with an ABI version: ``libz.so.1`` and ``libz.so.2`` are two, and the
    version is no release. ``None`` for any other file and for an extension
    module, the project's own code.

    A library is a candidate in a vendoring tool's directory
    (:func:`in_vendor_directory`) or not."""
    base = Path(filename).name
    found = _LIBRARY_RE.fullmatch(base)
    if found is None or _MODULE_RE.fullmatch(base):
        return None
    return found[0] if found["abi"] else found["stem"]


def in_vendor_directory(filename: str) -> bool:
    """Whether *filename* is in a directory a vendoring tool writes:
    auditwheel and delvewheel ``<package>.libs/``, delocate
    ``<package>/.dylibs/``."""
    for part in Path(filename).parts[:-1]:
        if part.endswith(".libs") or part == ".dylibs":
            return True
    return False


def find_phantom_dependencies(files: list[ProjectFile]) -> list[PhantomDependency]:
    """Scan a list of project files (e.g. from Hatchling or a parsed wheel)
    to find phantom binary dependencies.

    Args:
        files: List of ProjectFile objects.

    Returns:
        List of PhantomDependency objects.
    """
    phantom_deps: list[PhantomDependency] = []

    for file in files:
        name = _library_name(file.distribution_path)
        if name is not None:
            phantom_deps.append(
                PhantomDependency(
                    name=name,
                    file_path=file.distribution_path,
                    digest_sha256=file.digest_sha256,
                    digest_sha512=file.digest_sha512,
                    version=None,
                    digest_stated=file.stand_in_pointer is not None,
                    vendored=in_vendor_directory(file.distribution_path),
                )
            )

    return phantom_deps
