# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two sources of one model's licence, its file and the card beside it: which
licences of the card the file does not state (:func:`differing_licences`), and
the conflict record of both (:func:`model_licence_record`), each of which is
declared.

See also: :mod:`pitloom.enrich._readme_licence` (which reads the card),
:mod:`pitloom.extract._license_root_record` (the record of a package).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace
from typing import cast

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.legacy_entry import claims_entry
from pitloom.extract._license_classify import is_vague_license_value, is_weak_licence
from pitloom.extract._license_relation import relate
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootLicence,
    RootRead,
    same_words,
)
from pitloom.extract._license_root_record import Group, Statements, licence_record
from pitloom.extract._license_root_sides import licence_key
from pitloom.extract._license_statement import (
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_words import is_name_of

__all__ = ["differing_licences", "model_licence_record", "names_no_licence_value"]


def names_no_licence_value(text: str) -> bool:
    """Whether *text* is a placeholder (``unknown``, ``other``): no claim."""
    return is_vague_license_value(text) or is_weak_licence(text)


def _read(text: str) -> LicenseStatement:
    # a text, as opposed to no text, always has a statement
    source = StatementSource(DECLARED_KEY)
    return cast(LicenseStatement, read_statement(text, source, beside_stated=True))


_LAST_WORD = re.compile(r"\W+licen[cs]e\W*$")
#: What two spellings of one name may differ in: all but a letter, a digit,
#: a ``+`` and the point inside a version.
_FILLER = re.compile(r"[^\w+.]|_|(?<!\d)\.|\.(?!\d)")


def _spelling(text: str) -> str:
    """The name *text* with no spaces, signs, case and last word *License*:
    ``CreativeML Open RAIL-M`` is the card's ``creativeml-openrail-m``."""
    words = same_words(text).casefold()
    return _FILLER.sub("", _LAST_WORD.sub("", words)) or words


def _agree(left: str, right: str) -> bool:
    """Whether the licence texts *left* and *right* state one licence, in any
    spelling, or one a more exact form, or a term, of the other."""
    if licence_key(left) == licence_key(right):
        return True
    if _spelling(left) == _spelling(right):
        return True
    first, second = _read(left), _read(right)
    if not relate(first, second).conflict:
        return True
    return any(
        one.expression is None and is_name_of(one.written or "", other)
        for one, other in ((first, second), (second, first))
    )


def differing_licences(own: Sequence[str], others: Sequence[str]) -> tuple[str, ...]:
    """Each of *others*, one source's licences, that agrees with none of
    *own*, another's. A placeholder differs from nothing."""
    return tuple(
        text
        for text in others
        if not names_no_licence_value(text)
        and not any(_agree(one, text) for one in own)
    )


def _root_read(text: str, claim: cm.Claim) -> RootRead:
    """*text* with its *claim*, as the record of a package takes it."""
    licence = RootLicence(text, claims_entry(held=(claim,)))
    return RootRead(_read(text), licence, "", text, claim.source)


def model_licence_record(
    model: AiModelMetadata, claims: Sequence[tuple[str, cm.Claim]]
) -> cm.ConflictRecord | None:
    """The conflict record of the licence of *model*, whose own source states
    each licence of *claims*, with its claim, and whose card states another
    (:attr:`~pitloom.core.ai_metadata.AiModelMetadata.beside_licences`): every
    one that is declared is ``coexisting``. No reason why nothing is
    concluded, as no licence of a model ever is. ``None`` with no such card."""
    beside = model.beside_licences
    if beside is None:
        return None
    declared = [*claims, *((text, beside.claim) for text in beside.differing)]
    reads = [_root_read(text, claim) for text, claim in declared]
    agreeing = [
        _root_read(text, beside.claim)
        for text in beside.texts
        if text not in beside.differing
        and licence_key(text) in {licence_key(one) for one, _ in claims}
    ]
    record = licence_record(
        Statements(
            declared=reads,
            metadata=[Group(agreeing, False)],
            disagree=True,
        )
    )
    return None if record is None else replace(record, no_conclusion=None)
