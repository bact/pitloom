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
from typing import Final, cast

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim_entry import claims_entry
from pitloom.extract._license import stating_file
from pitloom.extract._license_classify import is_vague_license_value, is_weak_licence
from pitloom.extract._license_declared import is_name_of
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
    "differing_licences",
    "leaves_open",
    "model_licence_record",
    "names_no_licence_value",
    "names_one_of",
    "record_of_none",
    "stated_read",
    "states_another_licence",
]


def names_no_licence_value(text: str) -> bool:
    """Whether *text* is a placeholder (``unknown``, ``other``): no claim."""
    return is_vague_license_value(text) or is_weak_licence(text)


def _read(text: str) -> LicenseStatement:
    # a text, as opposed to no text, always has a statement
    source = StatementSource(DECLARED_KEY)
    return cast(LicenseStatement, read_statement(text, source, beside_stated=True))


_LAST_WORD = re.compile(r"[^\w+]+licen[cs]e\W*$")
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


#: Words that name no licence: they point to one, or say that there is one.
_NAMING_NONE = frozenset(
    "a an and any approved are as at available below by card check custom description "
    "details dual file files follows for free full found given here in info "
    "information is it later license licence licensed licences licenses "
    "licensing link many model more multiple n/a newer none not of on open or osi "
    "other our page please provided read readme refer repo repository see several "
    "source specified stated tba tbd terms text the this to todo under undefined "
    "unknown unspecified unstated use various version website with".split()
)
_WORD = re.compile(r"[^\s()\[\]{}<>\"',;:]+")
_LETTERS = re.compile(r"[^\W\d_]{2}")
_FILE_NAME = re.compile(r"(licen[cs]e|copying|readme)\.\w+", re.IGNORECASE)
_VERSION_WORD = re.compile(r",?\s+version\s+(?=\d)", re.IGNORECASE)
_CHOICE = re.compile(r"\s+(?:and|or)\s+|[/,;&]", re.IGNORECASE)
#: The end of an id that its bare name (``CC-BY-NC``, ``GPL``) does not have.
_VERSION = re.compile(r"-v?\d[\d.]*(-only|-or-later)?$")


def _name_in(text: str) -> str:
    """The words of *text* that may name a licence; none in ``see LICENSE``, nor
    in a version alone (``v3``)."""
    words = [word.strip(".!?*-_") for word in _WORD.findall(text)]
    name = " ".join(
        word
        for word in words
        if word
        and word.casefold() not in _NAMING_NONE
        and _FILE_NAME.fullmatch(word) is None
    )
    return name if _LETTERS.search(name) else ""


def _is_named_by(name: str, found: str) -> bool:
    """Whether *name*, words of a value, is the name of the licence *found*,
    in any spelling, its version stated or not."""
    name = _VERSION_WORD.sub(" v", name)
    plain = re.sub(r"^gnu\s+", "", name, flags=re.IGNORECASE)
    return (
        _agree(name, found)
        or _agree(plain, found)
        or _spelling(name) == _spelling(_VERSION.sub("", found))
    )


def names_one_of(text: str, found: Sequence[str]) -> bool:
    """Whether *text*, a value or a line, is the name of one of the licences
    *found*, in any spelling, with words that name none beside it or not
    (``MIT License (see LICENSE)``)."""
    names = {text, _name_in(text)} - {""}
    return any(_is_named_by(name, one) for name in names for one in found)


def states_another_licence(
    text: str, found: Sequence[str], file_names: Sequence[str]
) -> bool:
    """Whether *text*, the licence a model states, is no SPDX id and names a
    licence (``llama3``) that is none of those *found* in its licence files, whose
    names are *file_names*. One of several that it joins (``MIT and Acme``, ``MIT
    or Acme``) is enough: the one found is not what the model states. Not a value
    that names none (``other``, ``Dual``, ``see LICENSE``, a link to one of the
    files), nor one that names one found (``Apache``, ``MIT/X11``)."""
    if not found or names_no_licence_value(text) or _read(text).expression:
        return False
    is_link = "://" in text
    if is_link and text.rstrip("/").rpartition("/")[2] in file_names:
        return False
    if names_one_of(text, found):
        return False
    parts = [text] if is_link else _CHOICE.split(text)
    names = [name for part in parts if (name := _name_in(part))]
    return not all(names_one_of(name, found) for name in names)


#: Whether a licence file that was not read (over a cap, a pointer, a link out,
#: an error) leaves the licence of a model open. The one place that decides it.
UNREAD_FILE_LEAVES_OPEN: Final = False


def leaves_open(outcome: cm.SourceOutcome, *, declares: bool) -> bool:
    """Whether *outcome*, that of a licence file, is why no licence is concluded
    for a model whose document *declares* one and concludes none: read, and not
    settled, one whose comparison stops at a cap too. Where the document declares
    none, only a changed text of a licence is, which leaves any licence open."""
    if outcome.source.kind not in (cm.KIND_PACKAGE_FILE, cm.KIND_POINTER):
        return False
    if outcome.outcome == cm.OUTCOME_INCONCLUSIVE:
        return declares or outcome.reason == cm.NO_CLAIM_NEAR_MISS
    if outcome.note in (FILE_CAP.note, PACKAGE_CAP.note):
        return declares
    return UNREAD_FILE_LEAVES_OPEN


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
    return RootRead(_read(text), licence, shown, text, claim.source)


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
