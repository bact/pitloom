# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The typed claims of the ``setup.py`` and ``setup.cfg`` options, written
as today's entries.

A ``setup.cfg`` key is ``read``, its location the key itself
(``metadata.author_email``). A ``setup.py`` keyword is ``parsed``, found
in source without running it (ruled), its location the keyword
(``author``); the technique ``call-keyword`` is not registered yet, so
the claim has none. An author field that was split is ``parsed`` with
``list-split``. Each entry prints today's ``Field`` text
(``metadata.author/author_email``, ``setup(author=...)``) through
:class:`~pitloom.core.legacy_entry.LegacyForm`, not the location.

See also: :mod:`pitloom.extract.project._setuptools_options`.
"""

from __future__ import annotations

import dataclasses
from typing import NamedTuple

from pitloom.core import claim as cm
from pitloom.core.field_origin import (
    FieldOrigin,
    dotted_key,
    located,
    split_claim,
    stated_claim,
)
from pitloom.core.legacy_entry import LegacyForm, claims_entry, legacy_claim_entry

__all__ = [
    "SETUP_CFG",
    "SETUP_PY",
    "Located",
    "files_entry",
    "joint_entry",
    "option_claim",
    "option_entry",
    "split_claim",
]

SETUP_PY = "setup.py"
SETUP_CFG = "setup.cfg"


def option_claim(field: str, origin: FieldOrigin, location: str) -> cm.Claim:
    """The claim that the file of *origin* states *field* at *location*:
    a ``setup.py`` keyword ``parsed``, ``call-keyword`` (ruled 2026-12-08),
    a ``setup.cfg`` key ``read``."""
    source = cm.SourceRef(label=origin.file, kind=cm.KIND_MANIFEST, location=location)
    claim = stated_claim(field, source)
    if origin.file == SETUP_PY:
        return dataclasses.replace(
            claim, method=cm.PARSED, technique=cm.TECHNIQUE_CALL_KEYWORD
        )
    return claim


class Located(NamedTuple):
    """One option's claim, its *file* and the *location* it was read at
    (``metadata.author``, the keyword ``author``)."""

    file: str
    location: str
    claim: cm.Claim

    def at_part(self, label: str) -> Located:
        """This option, a table (``metadata.project_urls``), at its part
        *label*: ``metadata.project_urls.Source``, quoted as TOML quotes a
        key."""
        return Located(
            self.file, dotted_key(*self.location.split("."), label), self.claim
        )

    def claim_of(self, field: str) -> cm.Claim:
        """The claim of *field* at this option's location alone."""
        return _at(self.claim, field, self.file, self.location)


def _at(
    claim: cm.Claim, field: str, file: str, location: str | tuple[str, ...] | None
) -> cm.Claim:
    """*claim* of *field*, that the manifest *file* states at *location*."""
    source = cm.SourceRef(label=file, kind=cm.KIND_MANIFEST, location=location)
    return dataclasses.replace(claim, field=field, source=source)


def files_entry(field: str, options: list[Located], *, split: bool) -> str:
    """The entry of *field* in the claim form, built from *options*: one
    claim per file (``setup.py`` first), its location the keys of that file
    read (a list for several), ``list-split`` when *split* (the value was
    split into several authors)."""
    found = []
    for name in (SETUP_PY, SETUP_CFG):
        same = [option for option in options if option.file == name]
        if not same:
            continue
        keys = located(dict.fromkeys(option.location for option in same))
        claim = _at(same[0].claim, field, name, keys)
        if split:
            claim = split_claim(claim)
        found.append(claim)
    return claims_entry(*found)


def option_entry(claim: cm.Claim, origin: FieldOrigin, *, split: bool = False) -> str:
    """*claim* as today's entry, ``Field`` the text of *origin*; *split*:
    the value was split into several authors (``parsed``, ``list-split``)."""
    return legacy_claim_entry(
        split_claim(claim) if split else claim, LegacyForm(field=origin.field)
    )


def joint_entry(field: str, files: list[str], texts: list[str], *, split: bool) -> str:
    """The entry of *field* built from options of both files, as today: one
    source naming *files*, ``Field`` the *texts* joined. Its two claims (one
    per file) and its location list wait for the output change; the claim
    here has no location."""
    source = cm.SourceRef(label=", ".join(files), kind=cm.KIND_MANIFEST)
    claim = stated_claim(field, source)
    return option_entry(claim, FieldOrigin(source.label, ", ".join(texts)), split=split)
