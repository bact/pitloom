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

from pitloom.core import claim as cm
from pitloom.core.field_origin import FieldOrigin, stated_claim
from pitloom.core.legacy_entry import LegacyForm, legacy_claim_entry

__all__ = [
    "SETUP_CFG",
    "SETUP_PY",
    "joint_entry",
    "option_claim",
    "option_entry",
    "split_claim",
]

SETUP_PY = "setup.py"
SETUP_CFG = "setup.cfg"

#: The registered technique of a text split into several values.
_LIST_SPLIT = "list-split"


def option_claim(field: str, origin: FieldOrigin, location: str) -> cm.Claim:
    """The claim that the file of *origin* states *field* at *location*:
    ``parsed`` for a ``setup.py`` keyword, ``read`` for a ``setup.cfg``
    key."""
    source = cm.SourceRef(label=origin.file, kind=cm.KIND_MANIFEST, location=location)
    claim = stated_claim(field, source)
    if origin.file == SETUP_PY:
        return dataclasses.replace(claim, method=cm.PARSED)
    return claim


def option_entry(claim: cm.Claim, origin: FieldOrigin, *, split: bool = False) -> str:
    """*claim* as today's entry, ``Field`` the text of *origin*; *split*:
    the value was split into several authors (``parsed``, ``list-split``)."""
    return legacy_claim_entry(
        split_claim(claim) if split else claim, LegacyForm(field=origin.field)
    )


def split_claim(claim: cm.Claim) -> cm.Claim:
    """*claim* for a value split into several (authors): ``parsed``,
    ``list-split``."""
    return dataclasses.replace(claim, method=cm.PARSED, technique=_LIST_SPLIT)


def joint_entry(field: str, files: list[str], texts: list[str], *, split: bool) -> str:
    """The entry of *field* built from options of both files, as today: one
    source naming *files*, ``Field`` the *texts* joined. Its two claims (one
    per file) and its location list wait for the output change; the claim
    here has no location."""
    source = cm.SourceRef(label=", ".join(files), kind=cm.KIND_MANIFEST)
    claim = stated_claim(field, source)
    return option_entry(claim, FieldOrigin(source.label, ", ".join(texts)), split=split)
