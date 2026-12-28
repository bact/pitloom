# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Provenance entries of a source's own statement, written out key by key:
what a test compares an entry with, apart from the printer that made it."""

from __future__ import annotations

from importlib.metadata import version
from typing import Final

#: LicenseID as a claim names it.
LICENSEID: Final = f"licenseid {version('licenseid')}"
#: How a ``setup.py`` keyword is read.
CALL_KEYWORD: Final = "Method: parsed | Technique: call-keyword"
_MATCHED: Final = f"Method: matched | Technique: license-text | Tool: {LICENSEID}"


def claim_entry(
    source: str,
    location: str | None = None,
    container: str | None = None,
    *,
    package: str | None = None,
    how: str = "",
    matched: bool = False,
) -> str:
    """The entry of what *source* (``label | Kind: kind``) states at
    *location*: read as *how* says (``Tool: hatchling 1.0``), or a licence
    text LicenseID *matched*."""
    keys = [f"Source: {source}"]
    keys += [f"Location: {location}"] if location else []
    keys += [f"Container: {container}"] if container else []
    keys += [f"Package: {package}"] if package else []
    keys += ["Asserter: originator"]
    keys += [_MATCHED if matched else how] if matched or how else []
    return " | ".join([*keys, "Basis: declared"])
