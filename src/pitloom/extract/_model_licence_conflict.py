# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two sources of one model's licence, its file and the card beside it: which
licences of the card the file does not state (:func:`differing_licences`), and
the conflict record of both (:func:`model_licence_record`), each of which is
declared.

See also: :mod:`pitloom.extract._license_value_names` (names that are no SPDX id),
:mod:`pitloom.enrich._readme_licence` (which reads the card),
:mod:`pitloom.extract._license_root_record` (the record of a package).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace
from typing import Final

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim.outcome_names import REASON_OUTSIDE_PROJECT
from pitloom.core.claim_entry import claims_entry
from pitloom.extract._license import stating_file
from pitloom.extract._license_gnu_names import (
    names_gnu_licence,
    says_later,
)
from pitloom.extract._license_root_read import RootLicence, RootRead
from pitloom.extract._license_root_record import Group, Statements, licence_record
from pitloom.extract._license_texts_held import FILE_CAP, PACKAGE_CAP
from pitloom.extract._license_value_names import (
    licence_key,
    licences_agree,
    names_no_licence_value,
    read_name,
    read_value,
)

__all__ = [
    "allows_later_alone",
    "declared_licences_record",
    "differing_licences",
    "leaves_open",
    "model_licence_record",
    "record_of_none",
    "stated_read",
]


#: One id of a licence expression, and the end of one that allows later versions.
_ID: Final = re.compile(r"[A-Za-z0-9.+-]+")
_LATER: Final = "-or-later"


def _versions_of(text: str, ending: str) -> set[str]:
    """The ids of *text*, a licence value, that end with *ending*, without it."""
    ids = _ID.findall(read_name(text).expression or "")
    return {one.removesuffix(ending) for one in ids if one.endswith(ending)}


def _allows_later(text: str) -> bool:
    """Whether *text*, a licence value, allows the later versions of a GNU licence."""
    if read_name(text).expression:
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
        or (not read_name(one).expression and names_gnu_licence(one))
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
    agreeing_files: Sequence[RootRead] = (),
) -> cm.ConflictRecord | None:
    """The conflict record of the licence of *model*, whose own source states
    each licence of *claims*, with its claim, and whose card states another
    (:attr:`~pitloom.core.ai_metadata.AiModelMetadata.beside_licences`), or
    whose licence *files* do, or whose *agreeing_files* state some of its licences
    only: every one that is declared is ``coexisting``. ``None`` when none differs."""
    beside = model.beside_licences
    if beside is None and not files and not agreeing_files:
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
            metadata=[Group([*agreeing, *agreeing_files], False)],
            disagree=True,
        )
    )
