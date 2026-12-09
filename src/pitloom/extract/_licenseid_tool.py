# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""LicenseID as the ``Tool`` of a licence match: its installed version,
and what is written when that version cannot be read.

:func:`licenseid_version` is the one lookup. Every writer of a match
reads it through this module: the string front
(:func:`with_tool`, for a caller that holds its entry as a string) and
the claim route (:func:`licenseid_tool`, the claim's ``Tool``, and
:func:`names_version`, whether today's entry writes it). When the
version cannot be read the entry has no ``Tool`` and nothing is said or
raised.

See also: :mod:`pitloom.extract._license` (the string front) and
:mod:`pitloom.extract._license_entries` (the claim route).
"""

from __future__ import annotations

import functools
from importlib.metadata import PackageNotFoundError, version
from typing import Final

from pitloom.core.provenance import provenance_segment

__all__ = [
    "LICENSEID",
    "clear_version_cache",
    "licenseid_tool",
    "licenseid_version",
    "names_version",
    "with_tool",
]

#: The distribution name of LicenseID, and the ``Tool`` of a claim whose
#: tool version could not be read.
LICENSEID: Final = "licenseid"

#: What a lookup that cannot read the version raises. Measured on Python
#: 3.10 to 3.14, :func:`importlib.metadata.version` raises two of these:
#: ``PackageNotFoundError`` (no distribution) and ``UnicodeDecodeError``
#: (metadata that is not UTF-8). ``KeyError`` and ``OSError`` were not
#: seen raised: they are named for a later Python that raises one for
#: metadata with no ``Version`` or metadata it cannot open, both of which
#: give ``None`` today.
_UNREADABLE: Final = (PackageNotFoundError, UnicodeDecodeError, KeyError, OSError)


@functools.lru_cache(maxsize=1)
def _installed_version() -> str:
    """What :func:`importlib.metadata.version` gives for LicenseID, kept;
    an error it raises is not kept."""
    return version(LICENSEID)


def clear_version_cache() -> None:
    """Forget the version :func:`licenseid_version` read."""
    _installed_version.cache_clear()


def licenseid_version() -> str | None:
    """The version of the installed LicenseID, looked up until it is read
    once; ``None``, silently, when the lookup raises one of
    :data:`_UNREADABLE`, or gives no text: ``None``, measured on Python
    3.10 to 3.14 for metadata that is missing, empty, a directory, not
    opened or without ``Version``. Neither is kept."""
    try:
        found: object = _installed_version()
    except _UNREADABLE:
        return None
    if isinstance(found, str):
        return found
    clear_version_cache()
    return None


def _versioned(found: str) -> str:
    return f"{LICENSEID}=={found}"


def licenseid_tool() -> str:
    """The ``Tool`` of a claim LicenseID's match made:
    ``licenseid==<version>``, or :data:`LICENSEID` alone when the version
    cannot be read (a match always names its tool)."""
    found = licenseid_version()
    if found is None:
        return LICENSEID
    return _versioned(found)


def names_version(tool: str | None) -> bool:
    """Whether *tool*, a claim's ``Tool`` from :func:`licenseid_tool`,
    names a version: today's entry writes ``Tool`` only then."""
    return tool != LICENSEID


def with_tool(entry: str) -> str:
    """*entry*, today's entry of a match held as a string, with ``Tool``
    (``licenseid==<version>``); unchanged when the version cannot be
    read."""
    found = licenseid_version()
    if found is None:
        return entry
    return provenance_segment(entry, "Tool", _versioned(found))
