# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""LicenseID as the ``Tool`` of a licence match: its installed version,
and what is written when that version cannot be read.

The lookup is :func:`pitloom.core.installed_tool.installed_version`, the
one every tool of a claim is read by. A claim names the tool alone when its
version cannot be read, and the writer of a package's claims says so once
(:mod:`pitloom.assemble.spdx3._license_package_claims`).

See also: :mod:`pitloom.extract._license_entries` (the claim of a match).
"""

from __future__ import annotations

from typing import Final

from pitloom.core.installed_tool import installed_version, versioned_tool

__all__ = [
    "LICENSEID",
    "licenseid_tool",
    "licenseid_version",
    "names_version",
]

#: The distribution name of LicenseID, and the ``Tool`` of a claim whose
#: tool version could not be read.
LICENSEID: Final = "licenseid"


def licenseid_version() -> str | None:
    """The version of the installed LicenseID; ``None``, silently, when it
    cannot be read
    (:func:`~pitloom.core.installed_tool.installed_version`)."""
    return installed_version(LICENSEID)


def licenseid_tool() -> str:
    """The ``Tool`` of a claim LicenseID's match made:
    ``licenseid <version>``, or :data:`LICENSEID` alone when the version
    cannot be read (a match always names its tool)."""
    found = licenseid_version()
    if found is None:
        return LICENSEID
    return versioned_tool(LICENSEID, found)


def names_version(tool: str | None) -> bool:
    """Whether *tool*, a claim's ``Tool`` from :func:`licenseid_tool`,
    names a version."""
    return tool != LICENSEID
