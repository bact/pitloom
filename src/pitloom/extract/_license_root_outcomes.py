# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcomes of a package's licence: each of its licence files that
gave no licence claim, read or not, and each stated value passed over.

One record per source, true to the stderr line of the same file
(:func:`~pitloom.extract._license_root_files.say_files`). A file that
declares a licence, or whose words are declared as they are written, has a
claim and no outcome. A blank one says nothing and has none either. A file of
a dependency that was read has one only when it stopped a conclusion, or is in
words of its own and none is concluded; the project's always.

See also: :mod:`pitloom.extract._license_root` (the caller),
:mod:`pitloom.extract._license_outcomes` (a file not read) and
:data:`pitloom.extract._license_claims.NAMING_REASONS` (the reasons the
candidates of the conflict record carry too).
"""

from __future__ import annotations

from collections.abc import Container, Iterable, Sequence
from dataclasses import replace

from pitloom.core import claim as cm
from pitloom.core.claim.outcome_names import REASON_FORMAT_UNSUPPORTED
from pitloom.core.lfs_pointer import is_pointer_text
from pitloom.core.license_text_ref import is_plain_text, same_words
from pitloom.core.stated_licence import LicenceFilesTried, StatedLicence
from pitloom.extract._license_claims import NAMING_REASONS
from pitloom.extract._license_classify import is_weak_licence
from pitloom.extract._license_outcomes import POINTER, Unread, over_cap, tried_files
from pitloom.extract._license_root_files import NOTHING_HELD, Outcome
from pitloom.extract._license_root_read import RootRead
from pitloom.extract._license_statement import MATCHED, NO_MATCH, NOT_READ
from pitloom.extract._license_text_length import MATCH_CAPS
from pitloom.extract._license_words import names_a_licence
from pitloom.log_masking import masked_text

__all__ = ["file_outcome", "licence_outcomes"]

#: The ``Note`` of a text not matched because the LicenseID database is
#: missing or cannot be used.
_DATABASE_NOTE = "LicenseID database"


def _reason(read: RootRead) -> str:
    """Why *read*, which was read and declares nothing, gave no claim."""
    found = read.statement
    if found.outcome in NAMING_REASONS:
        return NAMING_REASONS[found.outcome]
    matched = found.outcome == NO_MATCH and found.method == MATCHED
    # a file's words may name licences; a value passed over is said to name none
    in_words = found.path is not None and not is_weak_licence(read.licence.value)
    if matched or (in_words and names_a_licence(read.text)):
        return cm.NO_CLAIM_NO_MATCH
    return cm.NO_CLAIM_NAMES_NO_LICENSE


def _why(read: RootRead) -> Unread:
    """The outcome of *read*, which gave no claim, and its reason."""
    if read.over_cap is not None:
        return over_cap(read.over_cap)
    licence = read.statement.beside_terms
    note = None if licence is None else f"{licence}, with further terms"
    return Unread(cm.OUTCOME_INCONCLUSIVE, _reason(read), note)


def file_outcome(
    read: RootRead, held: Outcome = NOTHING_HELD
) -> cm.SourceOutcome | None:
    """The record of the licence file *read*, true to what the SBOM *held* of
    its package; ``None`` when it gave a claim, or when it is a dependency's,
    was read and matched, and is not why no licence is concluded (``held.blocking``)
    nor in words of its own where none is (``held.own_words``)."""
    found, source = read.statement, read.source
    if source is None or read.declares or same_words(read.text) in held.written:
        return None
    if not read.text.strip():
        return None
    if not is_plain_text(read.text):
        return cm.SourceOutcome(
            source=source,
            outcome=cm.OUTCOME_FAILED,
            reason=REASON_FORMAT_UNSUPPORTED,
        )
    if (found.outcome, found.method) == (NOT_READ, MATCHED):
        return cm.SourceOutcome(
            source=source,
            outcome=cm.OUTCOME_FAILED,
            reason=cm.REASON_TOOL_MISSING,
            note=_DATABASE_NOTE,
        )
    telling = (*held.blocking, *held.own_words)
    is_detail = read.over_cap not in MATCH_CAPS and read not in telling
    if read.package is not None and is_detail:
        return None
    return cm.SourceOutcome(source=source, **_why(read)._asdict())


def _value_outcomes(
    passed: Iterable[RootRead], files: Sequence[RootRead]
) -> list[cm.SourceOutcome]:
    """The record of each value *passed* over, said by its ``INFO:`` line. A
    placeholder is no statement; the text of a file that a ``license.file``
    table names is that file's, which is among *files*."""
    words = {same_words(read.text) for read in files}
    return [
        cm.SourceOutcome(source=read.source, **_why(read)._asdict())
        for read in passed
        if read.source is not None
        and read.statement.path is None
        and not is_weak_licence(read.licence.value)
        and not (read.is_of_table and same_words(read.text) in words)
    ]


def _named_pointer(named: StatedLicence | None) -> tuple[cm.SourceOutcome, ...]:
    """The record of the file *named* by a ``license.file`` table when it is a
    Git LFS pointer, that of the same file read with the project's."""
    if named is None or not is_pointer_text(str(named.text)):
        return ()
    label, container = named.source.label, named.source.container
    return tried_files([], {label: POINTER}, container).outcomes


def _place(source: cm.SourceRef) -> tuple[str, str | None]:
    """The file *source* is, whatever its kind (a pointer's is another)."""
    return source.label, source.container


def _past_cap(
    tried: LicenceFilesTried | None,
    own: Container[tuple[str, str | None]],
) -> tuple[cm.SourceOutcome, ...]:
    """The one record of the files *tried* past the cap on their count, as one
    ``WARNING:`` says it: under the first that has no record or claim of its
    *own*, with how many such there are in its ``Note``; none when each has."""
    if tried is None:
        return ()
    left = [one for one in tried.past if _place(one.source) not in own]
    if not left:
        return ()
    note = f"{left[0].note}; {len(left)} of {tried.listed} not read for a licence"
    return (replace(left[0], note=note),)


def _masked(outcome: cm.SourceOutcome) -> cm.SourceOutcome:
    """*outcome* with a credential in the path of its source masked, as in the
    line of the file. A claim's source is written as it is and the credential
    said; that of a file which gave no claim need not reach the SBOM."""
    source = outcome.source
    return replace(outcome, source=replace(source, label=masked_text(source.label)))


def licence_outcomes(
    passed: Iterable[RootRead],
    files: Sequence[RootRead],
    held: Outcome,
    tried: LicenceFilesTried | None,
    named: StatedLicence | None = None,
) -> tuple[cm.SourceOutcome, ...]:
    """The source outcomes of one package's licence, one per source: the
    values *passed* over by its metadata, then its licence files in the order
    *tried*, those of *files* that gave no claim (true to what the SBOM
    *held*), those not read and the one record of those past the cap, then
    the one *named* by a ``license.file`` table alone."""
    whole = [r for r in files if r.statement.path is not None]
    unread = () if tried is None else tried.outcomes
    order = () if tried is None else tried.labels
    given = {
        _place(read.source): file_outcome(read, held)
        for read in whole
        if read.source is not None
    }
    for one in (*unread, *_named_pointer(named)):
        given.setdefault(_place(one.source), one)
    values = _value_outcomes(passed, whole)
    found = [one for one in given.values() if one is not None]
    found += _past_cap(tried, given)
    of_files = [o for o in values if o.source.kind == cm.KIND_PACKAGE_FILE]
    ranked = sorted(
        [*of_files, *found],
        key=lambda o: (
            order.index(o.source.label) if o.source.label in order else len(order)
        ),
    )
    first = [one for one in values if one not in of_files]
    return tuple(map(_masked, dict.fromkeys((*first, *ranked))))
