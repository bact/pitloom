# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two sources of one model's licence, its file and the card beside it: which
licences of the card the file does not state (:func:`differing_licences`), and
the conflict record of both (:func:`model_licence_record`), each of which is
declared.

See also: :mod:`pitloom.extract._model_licence_names` (names that are no SPDX id),
:mod:`pitloom.enrich._readme_licence` (which reads the card),
:mod:`pitloom.extract._license_root_record` (the record of a package).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace
from typing import Final, cast

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim.outcome_names import REASON_OUTSIDE_PROJECT
from pitloom.core.claim_entry import claims_entry
from pitloom.extract._license import stating_file
from pitloom.extract._license_classify import is_vague_license_value, is_weak_licence
from pitloom.extract._license_declared import is_name_of
from pitloom.extract._license_gnu_names import (
    is_variant_unread,
    names_gnu_licence,
    respelled,
    says_later,
)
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
from pitloom.extract._license_texts_held import FILE_CAP, PACKAGE_CAP

__all__ = [
    "allows_later_alone",
    "declared_licences_record",
    "differing_licences",
    "leaves_open",
    "licences_agree",
    "model_licence_record",
    "names_no_licence_value",
    "read_value",
    "record_of_none",
    "spelling",
    "stated_read",
]


def names_no_licence_value(text: str) -> bool:
    """Whether *text* is a placeholder (``unknown``, ``other``): no claim."""
    return is_vague_license_value(text) or is_weak_licence(text)


def read_value(text: str) -> LicenseStatement:
    """*text*, a licence value, as it is read beside another."""
    # a text, as opposed to no text, always has a statement
    source = StatementSource(DECLARED_KEY)
    return cast(LicenseStatement, read_statement(text, source, beside_stated=True))


_LAST_WORD = re.compile(r"(?<=[^\w+])licen[cs]e$")
#: What two spellings of one name may differ in: all but a letter, a digit,
#: a ``+`` and the point inside a version.
_FILLER = re.compile(r"[^\w+.]|_|(?<!\d)\.|\.(?!\d)")


def spelling(text: str) -> str:
    """The name *text* with no spaces, signs, case and last word *License*:
    ``CreativeML Open RAIL-M`` is the card's ``creativeml-openrail-m``."""
    words = same_words(text).casefold()
    end = len(words)
    while end and not (words[end - 1].isalnum() or words[end - 1] == "_"):
        end -= 1
    last = _LAST_WORD.search(words[:end])
    return _FILLER.sub("", words[: last.start()] if last else words) or words


#: One id of a licence expression, and the end of one that allows later versions.
_ID: Final = re.compile(r"[A-Za-z0-9.+-]+")
_LATER: Final = "-or-later"


def _read_name(text: str) -> LicenseStatement:
    """*text* as :func:`read_value` reads it, a GNU name in full by its words too
    (:func:`~pitloom.extract._license_gnu_names.respelled`)."""
    read = read_value(text)
    return read if read.expression else respelled(read) or read


def licences_agree(left: str, right: str) -> bool:
    """Whether the licence texts *left* and *right* state one licence, in any
    spelling, or one a more exact form, or a term, of the other."""
    if licence_key(left) == licence_key(right):
        return True
    if spelling(left) == spelling(right):
        return True
    first, second = _read_name(left), _read_name(right)
    if not relate(first, second).conflict:
        return True
    return any(
        one.expression is None
        and is_name_of(one.written or "", other)
        and not is_variant_unread([one], other.expression or "")
        for one, other in ((first, second), (second, first))
    )


def _versions_of(text: str, ending: str) -> set[str]:
    """The ids of *text*, a licence value, that end with *ending*, without it."""
    ids = _ID.findall(_read_name(text).expression or "")
    return {one.removesuffix(ending) for one in ids if one.endswith(ending)}


def _allows_later(text: str) -> bool:
    """Whether *text*, a licence value, allows the later versions of a GNU licence."""
    if _read_name(text).expression:
        return bool(_versions_of(text, _LATER))
    return names_gnu_licence(text) and says_later(text)


def allows_later_alone(text: str, own: Sequence[str]) -> bool:
    """Whether *text*, a licence value, allows the later versions of a GNU licence
    that *own*, another source's values, names (``GPL-3.0``, ``GPL``) and none of
    them does: with *own* alone, that version *only* would be concluded."""
    if not _allows_later(text) or any(map(_allows_later, own)):
        return False
    later = _versions_of(text, _LATER)
    return any(
        not later.isdisjoint(_versions_of(one, "-only") | _versions_of(one, ""))
        or (not _read_name(one).expression and names_gnu_licence(one))
        for one in own
    )


def differing_licences(own: Sequence[str], others: Sequence[str]) -> tuple[str, ...]:
    """Each of *others*, one source's licences, that agrees with none of
    *own*, another's. A placeholder differs from nothing."""
    return tuple(
        text
        for text in others
        if not names_no_licence_value(text)
        and not any(licences_agree(one, text) for one in own)
    )


def leaves_open(outcome: cm.SourceOutcome, *, declares: bool) -> bool:
    """Whether *outcome*, that of a licence file or a model card, is why no licence
    is concluded for a model whose document *declares* one and concludes none: read,
    and not settled, one whose comparison stops at a cap too. Where the document
    declares none, only a changed text of a licence is, or a file or card that was not
    read, which leave any licence open. A file outside the model's folder never is."""
    is_unread = outcome.outcome in (cm.OUTCOME_FAILED, cm.OUTCOME_REFUSED)
    if outcome.source.kind == cm.KIND_CARD:
        return is_unread
    if outcome.source.kind not in (cm.KIND_PACKAGE_FILE, cm.KIND_POINTER):
        return False
    if outcome.outcome == cm.OUTCOME_INCONCLUSIVE:
        return declares or outcome.reason == cm.NO_CLAIM_NEAR_MISS
    if outcome.note in (FILE_CAP.note, PACKAGE_CAP.note):
        return declares
    # with no LicenseID database, no file tells its licence
    never_open = (cm.REASON_TOOL_MISSING, REASON_OUTSIDE_PROJECT)
    return is_unread and outcome.reason not in never_open


def record_of_none(record: cm.ConflictRecord | None) -> cm.ConflictRecord | None:
    """*record* where a licence file in words of its own leaves the licence that
    it says Pitloom concluded open: without that candidate and its rule. *record*
    itself where it says that none is concluded; ``None`` where fewer than two
    candidates are left, so that nothing differs."""
    if record is None or record.no_conclusion is not None:
        return record
    slot = cm.LICENSE_CONCLUDED_SLOT
    kept = [i for i, one in enumerate(record.candidates) if one.slot != slot]
    if len(kept) < 2:
        return None
    place = {old: new for new, old in enumerate(kept)}
    return replace(
        record,
        candidates=tuple(record.candidates[i] for i in kept),
        grades=tuple(
            replace(one, pair=(place[one.pair[0]], place[one.pair[1]]))
            for one in record.grades
            if place.keys() >= set(one.pair)
        ),
        rules=tuple((name, rule) for name, rule in record.rules if name != slot),
        no_conclusion=cm.NO_CONCLUSION_STATEMENT_BLOCKS,
    )


def stated_read(text: str, claim: cm.Claim) -> RootRead:
    """*text* with its *claim*, as the record of a package takes it."""
    licence = RootLicence(text, claims_entry(held=(claim,)))
    shown = stating_file(licence.entry)
    return RootRead(read_value(text), licence, shown, text, claim.source)


def declared_licences_record(
    declared: Sequence[tuple[str, cm.Claim]],
) -> cm.ConflictRecord | None:
    """The conflict record of the licences *declared*, each with its claim, of
    which none is concluded; ``None`` for fewer than two that differ."""
    reads = [stated_read(text, claim) for text, claim in declared]
    return licence_record(Statements(declared=reads, read=reads, disagree=True))


def model_licence_record(
    model: AiModelMetadata,
    claims: Sequence[tuple[str, cm.Claim]],
    files: Sequence[RootRead] = (),
) -> cm.ConflictRecord | None:
    """The conflict record of the licence of *model*, whose own source states
    each licence of *claims*, with its claim, and whose card states another
    (:attr:`~pitloom.core.ai_metadata.AiModelMetadata.beside_licences`), or
    whose licence *files* do: every one that is declared is ``coexisting``.
    ``None`` when none differs."""
    beside = model.beside_licences
    if beside is None and not files:
        return None
    declared = [*claims, *(beside.differing_claims if beside else ())]
    reads = [*(stated_read(text, claim) for text, claim in declared), *files]
    own = {licence_key(text) for text, _ in claims}
    agreeing = [
        stated_read(text, claim)
        for text, claim in (beside.stated if beside else ())
        if licence_key(text) in own
    ]
    return licence_record(
        Statements(
            declared=reads,
            read=reads,
            metadata=[Group(agreeing, False)],
            disagree=True,
        )
    )
