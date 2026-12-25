# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""LicenseID as the ``Tool`` of a licence match: its installed version,
and what is written when that version cannot be read.

The lookup is :func:`pitloom.core.installed_tool.installed_version`, the
one every tool of a claim is read by. Every writer of a match reads it
through this module: the string front (:func:`with_tool`, for a caller
that holds its entry as a string) and the claim route
(:func:`licenseid_tool`, the claim's ``Tool``, and :func:`names_version`,
whether today's entry writes it). When the version cannot be read an
entry of today's form has no ``Tool`` and nothing is said; a claim names the
tool alone, and the writer of a package's claims says so once
(:mod:`pitloom.assemble.spdx3._license_package_claims`).

See also: :mod:`pitloom.extract._license` (the string front) and
:mod:`pitloom.extract._license_entries` (the claim route).
"""

from __future__ import annotations

from typing import Final

from pitloom.core.installed_tool import installed_version, versioned_tool
from pitloom.core.legacy_licence_entry import legacy_tool_text
from pitloom.core.provenance import provenance_segment

__all__ = [
    "LICENSEID",
    "licenseid_tool",
    "licenseid_version",
    "names_version",
    "with_tool",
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
    cannot be read (a match always names its tool). Today's entry writes
    it ``licenseid==<version>``
    (:func:`pitloom.core.legacy_licence_entry.legacy_tool_text`)."""
    found = licenseid_version()
    if found is None:
        return LICENSEID
    return versioned_tool(LICENSEID, found)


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
    tool = legacy_tool_text(versioned_tool(LICENSEID, found))
    return provenance_segment(entry, "Tool", tool)
