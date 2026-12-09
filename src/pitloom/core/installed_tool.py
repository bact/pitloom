# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``Tool`` of a claim: a library by the name and version installed.

:func:`versioned_tool` is the one writer of a claim's ``Tool``, in the
space form ``<name> <version>``. :func:`installed_version` is the
lenient, kept lookup (LicenseID's): a version that cannot be read is no
error, nothing is said and nothing is raised. :func:`installed_tool` is
the strict lookup (fickling's): only a library with no distribution
metadata is named alone.

See also: :mod:`pitloom.extract._licenseid_tool` (LicenseID as the tool
of a licence match, and what today's entry writes for it).
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version
from typing import Final

__all__ = [
    "clear_version_cache",
    "installed_tool",
    "installed_version",
    "versioned_tool",
]

#: What a lookup that cannot read the version raises. Measured on Python
#: 3.10 to 3.14, :func:`importlib.metadata.version` raises two of these:
#: ``PackageNotFoundError`` (no distribution) and ``UnicodeDecodeError``
#: (metadata that is not UTF-8). ``KeyError`` and ``OSError`` were not
#: seen raised: they are named for a later Python that raises one for
#: metadata with no ``Version`` or metadata it cannot open, both of which
#: give ``None`` today.
_UNREADABLE: Final = (PackageNotFoundError, UnicodeDecodeError, KeyError, OSError)

#: Each version read, by distribution name.
_VERSIONS: Final[dict[str, str]] = {}


def clear_version_cache() -> None:
    """Forget every version :func:`installed_version` read."""
    _VERSIONS.clear()


def installed_version(distribution: str) -> str | None:
    """The version of the installed *distribution*, looked up until it is
    read once; ``None``, silently, when the lookup raises one of
    :data:`_UNREADABLE`, or gives no text: ``None``, measured on Python
    3.10 to 3.14 for metadata that is missing, empty, a directory, not
    opened or without ``Version``. Neither is kept."""
    kept = _VERSIONS.get(distribution)
    if kept is not None:
        return kept
    try:
        found: object = version(distribution)
    except _UNREADABLE:
        return None
    if not isinstance(found, str):
        return None
    _VERSIONS[distribution] = found
    return found


def versioned_tool(distribution: str, found: str) -> str:
    """The ``Tool`` text of *distribution* at the version *found*: the
    space form ``<name> <version>`` (``fickling 0.1.3``), the one spelling
    of a claim's ``Tool``."""
    return f"{distribution} {found}"


def installed_tool(distribution: str) -> str:
    """The ``Tool`` text for the library *distribution*, which did the work
    of a claim: ``<name> <version>`` as installed (``fickling 0.1.3``), or
    the name alone when it is importable with no distribution metadata.

    Unlike :func:`installed_version`, nothing is kept and any other error
    of the lookup is raised.
    """
    try:
        found = version(distribution)
    except PackageNotFoundError:
        return distribution
    return versioned_tool(distribution, found)
