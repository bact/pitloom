# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Provenance entries of a source's own statement, written out key by key:
what a test compares an entry with, apart from the printer that made it; and
the entry of a library caller's own words."""

from __future__ import annotations

from dataclasses import replace
from importlib.metadata import version
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry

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


def words_entry(field: str, words: str, file: str = "tests/my.py") -> str:
    """The entry of *field* of the library caller *file*, whose own *words*
    say where the value is from: its claim, the words as the ``Note``."""
    source = cm.SourceRef(label=file, kind=cm.KIND_CALLER)
    return claims_entry(replace(caller_claim(field, words), source=source))


#: The kind of the source a file name in a test stands for, by its end; any
#: other label is a file of the package.
_KINDS: Final[dict[str, cm.SourceKind]] = {
    "pylock.toml": cm.KIND_LOCK_FILE,
    ".toml": cm.KIND_MANIFEST,
    "setup.py": cm.KIND_MANIFEST,
    "setup.cfg": cm.KIND_MANIFEST,
    ".lock": cm.KIND_LOCK_FILE,
    "requirements.txt": cm.KIND_LOCK_FILE,
    ".md": cm.KIND_CARD,
    ".gguf": cm.KIND_ARTIFACT_CONTENT,
}


def file_entry(
    label: str, location: str | None = None, *, note: str | None = None, field: str = ""
) -> str:
    """The entry of a value that the file *label* states at *location*: one
    ``originator`` claim, for a test that needs an entry and not what it says."""
    kinds = (kind for end, kind in _KINDS.items() if label.endswith(end))
    kind: cm.SourceKind = next(kinds, cm.KIND_PACKAGE_FILE)
    source = cm.SourceRef(label=label, kind=kind, location=location)
    return claims_entry(
        cm.Claim(
            field=field,
            source=source,
            asserter=cm.ORIGINATOR,
            basis=cm.DECLARED,
            note=note,
        )
    )
