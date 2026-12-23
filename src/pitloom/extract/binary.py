# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Heuristics for extracting phantom dependencies from Python wheels."""

from __future__ import annotations

from pathlib import Path

from pitloom.core.phantom_dependency import PhantomDependency
from pitloom.core.project import ProjectFile


def _is_phantom_binary(filename: str) -> bool:
    """Determine if a filename looks like a bundled third-party binary dependency.

    A binary is considered a "phantom dependency" if it is bundled inside the wheel
    (e.g., via auditwheel, delocate, delvewheel) rather than being a project-owned
    extension module (e.g. .cpython-310-x86_64-linux-gnu.so or .pyd).
    """
    path = Path(filename)
    name = path.name

    # Pre-compiled binaries usually have these extensions.
    if not name.endswith((".so", ".dylib", ".dll")):
        # .pyd (Windows extension modules) is deliberately excluded here;
        # bundled third-party binaries on Windows are .dll.
        return False

    # Exclude typical Python extension modules (e.g. built by setuptools/hatch)
    if ".cpython-" in name or ".abi3-" in name:
        return False

    # Any shared library that isn't an extension module is a candidate,
    # in a vendoring tool's directory (in_vendor_directory) or not.
    return True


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
        if _is_phantom_binary(file.distribution_path):
            name = Path(file.distribution_path).stem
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
