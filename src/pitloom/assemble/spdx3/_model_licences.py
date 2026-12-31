# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences of a model: those that it states itself (its file's metadata,
or its card), and those of the licence files of its folder or, for a Hugging
Face Hub model, of its repository.

- One licence stated, or none: the rules of a project's licence
  (:func:`~pitloom.extract._license_root.read_root_licences`).
- Several stated, by a list that does not say how they combine or by a card
  that differs from the model file: each is declared and none concluded. So is
  the licence of a file that agrees with none of them, said in one
  ``WARNING:``.
- A file in words of its own beside any other licence: that licence is
  declared and none concluded, for the words may be the model's licence
  (:func:`_beside_own_words`).
- A licence file, or the model's card, that is there and was not read: none is
  concluded, for it may state another licence.

See also: :mod:`pitloom.extract._model_licence_files` (which files are read),
:mod:`pitloom.assemble.spdx3._ai_licence` (the elements of these licences).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from dataclasses import replace
from typing import Final

from pitloom.assemble.spdx3._license_package_claims import (
    licence_claim_value,
    stated_licences,
)
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim_entry import claims_entry
from pitloom.core.invocation import called_by_script
from pitloom.core.licence_claims import licence_claims
from pitloom.core.license_text_ref import is_plain_text, reading_key
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import LicenceFilesRead
from pitloom.extract._license_conclude import (
    DEFAULT_CONVENTION,
    NO_CONVENTION,
    Convention,
)
from pitloom.extract._license_notice import without_copyright_lines
from pitloom.extract._license_root import (
    DECLARED_KEY,
    RootLicence,
    RootLicences,
    read_root_licences,
)
from pitloom.extract._license_root_file_conflict import say_differing_file
from pitloom.extract._license_root_files import (
    NOTHING_HELD,
    Outcome,
    outcome_of,
    say_files,
    say_passed_over,
)
from pitloom.extract._license_root_outcomes import licence_outcomes
from pitloom.extract._license_root_read import RootRead, read_alone, same_words
from pitloom.extract._license_statement import NO_MATCH, NOT_READ
from pitloom.extract._model_licence_conflict import (
    differing_licences,
    model_licence_record,
    names_no_licence_value,
    record_of_none,
    stated_read,
)
from pitloom.extract._model_licence_names import (
    names_one_of,
    states_another_licence,
)
from pitloom.messages import emit, say_summary
from pitloom.messages.licences import (
    LICENSE_CARD_NOT_READ,
    LICENSE_CUSTOM_TEXT,
    LICENSE_CUSTOM_TEXT_BLOCKS_LINE,
    LICENSE_CUSTOM_TEXT_BLOCKS_OPEN_LINE,
)

__all__ = ["model_licences", "own_licences"]

log = logging.getLogger(__name__)


def _further(model: AiModelMetadata) -> tuple[str, ...]:
    """The licences the source of the *model*'s own lists after the first."""
    return model.further_licenses.texts if model.further_licenses else ()


def _own_claims(model: AiModelMetadata) -> list[tuple[str, cm.Claim]]:
    """The licences the source of the *model*'s own licence states, each with
    the claim of that source."""
    if not model.license:
        return []
    given = model.provenance.get(cm.LICENSE_FIELD, "")
    claim = licence_claims(given, cm.LICENSE_FIELD)[0]
    return [(text, claim) for text in (model.license, *_further(model))]


def own_licences(model: AiModelMetadata) -> RootLicences:
    """The licences *model* states itself, with those of a card that differs:
    each declared, none concluded, and the conflict record of the two."""
    stated = stated_licences(
        model.provenance,
        model.license,
        model.further_licenses,
        model.beside_licences,
    )
    return RootLicences(stated, record=model_licence_record(model, _own_claims(model)))


def _placeholder(model: AiModelMetadata) -> tuple[str, cm.Claim] | None:
    """What the source of the *model*'s own licence states, with its claim, when
    it names no licence (``other``)."""
    if not (model.license or "").strip():
        return None
    text, claim = _own_claims(model)[0]
    return (text, claim) if names_no_licence_value(text) else None


def _from_one(
    model: AiModelMetadata, files: LicenceFilesRead, convention: Convention
) -> RootLicences:
    """The licences of a *model* that states one licence at most, and of its
    *files*, by the rules of a project's. A placeholder (``other``) gives way
    to what the files declare, and is said and recorded as passed over."""
    value = model.license if (model.license or "").strip() else None
    if value is not None and _is_apart(value, files):
        return _beside_several(model, files)
    placeholder = _placeholder(model) if files.stated else None
    if placeholder is None:
        return _by_the_rules(model, value, files, convention)
    found = _by_the_rules(model, None, files, convention)
    if not found.declared:
        return _by_the_rules(model, value, files, convention)
    passed = [stated_read(*placeholder)]
    instead = licence_claim_value(found.declared[0].value) or ""
    say_passed_over(passed, instead, model.resolve_name()[0])
    outcomes = licence_outcomes(passed, (), NOTHING_HELD, None)
    return found._replace(outcomes=(*outcomes, *found.outcomes))


def _is_apart(value: str, files: LicenceFilesRead) -> bool:
    """Whether *value*, the licence a model states, names one that is no SPDX
    licence (``llama3``) and none of those of its *files*."""
    reads = (read_alone(one, beside_stated=True) for one in files.stated)
    found = [read.licence.value for read in reads if read and read.declares]
    names = [one.source.label.rpartition("/")[2] for one in files.stated]
    return states_another_licence(value, found, names)


def _in_own_words(model: AiModelMetadata, files: LicenceFilesRead) -> list[RootRead]:
    """Those of *files* whose text is no known licence's, one too short to be
    any (``Acme Model Licence``) too; not one that declares a licence, or names
    one that the *model* or another file states (``GPL`` beside GPL-3.0-only), nor
    the text that the model itself holds, a placeholder, a file with copyright
    lines only, nor one that is not read as text or was not compared."""
    found = (read_alone(one, beside_stated=True) for one in files.stated)
    reads = [read for read in found if read is not None]
    beside = model.beside_licences
    stated = [model.license or "", *_further(model)]
    stated += [text for text, _ in beside.differing_claims] if beside else []
    words = {same_words(text) for text in stated}
    named = [one for one in stated if one.strip()]
    named += [read.licence.value for read in reads if read.declares]
    return [
        read
        for read in reads
        if _is_unrecognised(read)
        and same_words(read.text) not in words
        and not names_one_of(read.text, named)
    ]


#: What a line is set off by in Markdown, or a comment is written with.
_DECORATION: Final = " \t#*-_=<>!/"
_RESERVED: Final = re.compile(r"all rights reserved\W*", re.IGNORECASE)


def _is_notice_alone(text: str) -> bool:
    """Whether *text* holds copyright lines and nothing else, a heading, a rule or
    ``All rights reserved.`` on a line of its own aside."""
    lines = (line.strip(_DECORATION) for line in text.splitlines())
    kept = [line for line in lines if line and not _RESERVED.fullmatch(line)]
    return not (kept and without_copyright_lines("\n".join(kept)).strip())


def _is_unrecognised(read: RootRead) -> bool:
    """Whether the text of *read*, a licence file, is no known licence's."""
    if (
        read.declares
        or read.is_broken
        or read.over_cap
        or names_no_licence_value(read.text.strip())
    ):
        return False
    if read.is_value:
        return True
    found = read.statement
    is_short = found.outcome == NOT_READ and found.method != cm.MATCHED
    return (
        (found.outcome == NO_MATCH or is_short)
        and is_plain_text(read.text)
        and not _is_notice_alone(read.text)
    )


def _beside_own_words(
    model: AiModelMetadata, files: LicenceFilesRead
) -> RootLicences | None:
    """The licences of a *model* where one of its *files* is in words of its own
    and another licence is declared, the model's, its card's or that of another
    file: each declared, none concluded, and each such file said in one line.
    ``None`` where there is no such file, or nothing else that names a licence:
    its text is then the licence."""
    own = _in_own_words(model, files)
    if not own:
        return None
    apart = {read.source for read in own}
    others = tuple(one for one in files.stated if one.source not in apart)
    # no variant is chosen for a licence that is not concluded
    rest = _by_source(model, files._replace(stated=others), NO_CONVENTION)
    if not rest.declared or names_no_licence_value(rest.declared[0].value):
        return None
    settled = rest.concluded or rest.declared[0]
    beside = licence_claim_value(settled.value) or settled.value
    record = record_of_none(rest.record)
    # a list of licences, or a difference, leaves the licence open already
    is_open = rest.concluded is not None or not (record or model.further_licenses)
    _say_own_words(own, beside, is_open=is_open)
    held = Outcome(blocking=tuple(own), without_them=beside)
    outcomes = licence_outcomes((), own, held, None)
    return rest._replace(
        concluded=None, record=record, outcomes=(*rest.outcomes, *outcomes)
    )


def _say_own_words(own: Sequence[RootRead], beside: str, *, is_open: bool) -> None:
    """The line of each file of *own*, with the licence declared *beside* it: a
    ``WARNING:`` when nothing else leaves the conclusion open (*is_open*)."""
    for read in own:
        emit(
            log,
            LICENSE_CUSTOM_TEXT,
            logging.WARNING if is_open else logging.INFO,
            line=LICENSE_CUSTOM_TEXT_BLOCKS_OPEN_LINE
            if is_open
            else LICENSE_CUSTOM_TEXT_BLOCKS_LINE,
            once=f"{reading_key(read.shown, read.text)}|{beside}|{is_open}",
            file=read.shown,
            expression=beside,
        )


def _by_the_rules(
    model: AiModelMetadata,
    value: str | None,
    files: LicenceFilesRead,
    convention: Convention,
) -> RootLicences:
    """:func:`~pitloom.extract._license_root.read_root_licences` of *model*,
    which states the licence *value*, and of its *files*."""
    entry = {}
    if value is not None:
        given = model.provenance.get(cm.LICENSE_FIELD, "")
        claims = licence_claims(given, cm.LICENSE_FIELD)
        entry = {DECLARED_KEY: given or claims_entry(held=claims)}
    return read_root_licences(
        ProjectMetadata(
            name=model.resolve_name()[0],
            license_name=value,
            stated_licences=files.stated,
            provenance=entry,
            licence_files_tried=files.tried,
        ),
        convention,
    )


def _beside_several(model: AiModelMetadata, files: LicenceFilesRead) -> RootLicences:
    """The licences of a *model* that states several, or one that is none of its
    *files*', and those of its *files* that agree with none of them."""
    own = own_licences(model)
    reads = [r for one in files.stated if (r := read_alone(one, beside_stated=True))]
    texts = [one.value for one in own.declared]
    stated = [r for r in reads if r.declares]
    differing = differing_licences(texts, [r.licence.value for r in stated])
    apart: dict[str, RootRead] = {}
    for read in stated:
        if read.licence.value in differing:
            apart.setdefault(read.licence.value, read)
    claims = _own_claims(model)
    mine = [stated_read(text, claim) for text, claim in claims]
    held = outcome_of(texts, None, mine)
    say_files(reads, held)
    if apart:
        found = list(apart.values())
        name = model.resolve_name()[0]
        say_differing_file([*mine, *found], (), name, (), lambda _: True)
        own = own._replace(
            declared=(*own.declared, *(read.licence for read in found)),
            record=model_licence_record(model, claims, found),
        )
    return own._replace(outcomes=licence_outcomes((), reads, held, files.tried))


def _of_revision(found: RootLicences, files: LicenceFilesRead) -> RootLicences:
    """*found*, the claim of each licence declared by one of *files* with the
    rule that chose the revision they are of, if one did."""
    if files.rule is None:
        return found
    sources = {one.source for one in files.stated}

    def marked(one: RootLicence) -> RootLicence:
        claims = licence_claims(one.entry, cm.LICENSE_FIELD)
        if claims[0].source not in sources:
            return one
        claim = replace(claims[0], rule=files.rule)
        return one._replace(entry=claims_entry(claim, *claims[1:]))

    return found._replace(declared=tuple(map(marked, found.declared)))


def _by_source(
    model: AiModelMetadata, files: LicenceFilesRead, convention: Convention
) -> RootLicences:
    """The licences of *model* and its *files*, by what each states."""
    beside = _beside_own_words(model, files)
    if beside is not None:
        return beside
    if model.further_licenses or model.beside_licences:
        return _beside_several(model, files)
    return _from_one(model, files, convention)


def model_licences(
    model: AiModelMetadata, convention: Convention = DEFAULT_CONVENTION
) -> RootLicences:
    """The licences of *model*: each declared, and the one concluded, by
    *convention* (``license-variant``) where its variant is not stated."""
    files = model.licence_files or LicenceFilesRead()
    entry = model.provenance.get(cm.LICENSE_FIELD, "")
    if model.license and not (entry.strip() or called_by_script()):
        # no source and no script to name: declared with no claim
        texts = (model.license, *_further(model))
        return RootLicences(tuple(RootLicence(text, "") for text in texts))
    if model.card_unread is None:
        return _of_revision(_by_source(model, files, convention), files)
    # no variant is chosen for a licence that is not concluded
    found = _by_source(model, files, NO_CONVENTION)
    if found.concluded is not None:
        value = found.concluded.value
        say_summary(
            log,
            LICENSE_CARD_NOT_READ,
            once=f"card-not-read:{model.card_unread}|{value}",
            file=model.card_unread,
            expression=licence_claim_value(value) or value,
        )
        record = record_of_none(found.record)
        found = found._replace(concluded=None, record=record)
    return _of_revision(found, files)
