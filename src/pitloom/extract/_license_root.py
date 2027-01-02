# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licences of the main package: what each of its sources declares and
the one Pitloom concludes from them.

The settled licence of the project's metadata (``license_name``: every
manifest, header and installed copy is one statement, the first by the order
of the sources) and each of the project's own files (``LICENSE``,
``CITATION.cff``, ``codemeta.json``) are read alone, each is declared, and
:func:`~pitloom.extract._license_conclude.conclude` decides. A licence a
library caller concludes stands: Pitloom then concludes none.

See also: :mod:`pitloom.assemble.spdx3._license_conclusion` (what the SBOM
holds of it), :mod:`pitloom.extract._license_root_read` (one statement),
:mod:`pitloom.extract._license` (the readers' side) and
:mod:`pitloom.core.stated_licence` (what the readers carry).
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from typing import NamedTuple

from pitloom.core.claim import NO_CONCLUSION_DIFFERS, ConflictRecord, SourceOutcome
from pitloom.core.claim_entry import claims_entry
from pitloom.core.field_conflict import FieldConflict
from pitloom.core.invocation import caller_claim
from pitloom.core.license_text_ref import same_words, text_ref
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_classify import classify_license
from pitloom.extract._license_compare import each_statement
from pitloom.extract._license_conclude import (
    DEFAULT_CONVENTION,
    Convention,
)
from pitloom.extract._license_family_word import as_named, is_named_alone
from pitloom.extract._license_root_caller import (
    callers_own,
    is_of_caller,
    named_for_caller,
    say_caller_unused,
    settled_entry,
)
from pitloom.extract._license_root_changed import with_changed_texts
from pitloom.extract._license_root_conclude import conclude_from, is_unsettled
from pitloom.extract._license_root_disagree import disagree_beside
from pitloom.extract._license_root_file_conflict import (
    say_differing_file,
    say_differing_files,
)
from pitloom.extract._license_root_files import (
    NAMING,
    NOTHING_HELD,
    Outcome,
    custom_texts,
    outcome_of,
    say_files,
    say_passed_over,
    with_blocking,
)
from pitloom.extract._license_root_heard import Heard, heard_of, passed_lists
from pitloom.extract._license_root_lgpl import without_gpl_of_lgpl
from pitloom.extract._license_root_list import noted
from pitloom.extract._license_root_metadata_text import say_metadata_text
from pitloom.extract._license_root_outcomes import licence_outcomes
from pitloom.extract._license_root_read import (
    CONCLUDED_KEY,
    DECLARED_KEY,
    LICENCE_ARGUMENTS,
    RootLicence,
    RootRead,
    apart_from,
    is_project_file,
    metadata_read,
    other_metadata,
    read_alone,
)
from pitloom.extract._license_root_record import Statements, licence_record
from pitloom.extract._license_root_statements import disputed_texts, with_metadata
from pitloom.extract._license_root_values import (
    licence_of,
    licences_recorded,
    value_of,
)
from pitloom.extract._license_root_variant import say_open_variants
from pitloom.extract._license_statement import (
    NO_MATCH,
)
from pitloom.extract._license_ungraded import ungraded_package
from pitloom.extract._license_unread import leaves_unread

__all__ = ["CONCLUDED_KEY", "DECLARED_KEY", "LICENCE_ARGUMENTS", "RootLicence"]
__all__ += ["RootLicences", "read_root_licences"]


class RootLicences(NamedTuple):
    """The licences of the main package: each one *declared*, the metadata's
    first, then the files' in their order; the one *concluded*, or ``None``;
    *record*, the conflict record of all that its sources say
    (:func:`~pitloom.extract._license_root_record.licence_record`); *held*,
    the files whose own words are the licence unless a later source names one
    (:func:`read_root_licences`)."""

    declared: tuple[RootLicence, ...] = ()
    concluded: RootLicence | None = None
    record: ConflictRecord | None = None
    #: The texts whose credentials are masked wherever the SBOM states them
    #: (:func:`~pitloom.extract._license_root_statements.disputed_texts`), not
    #: in *record* alone.
    disputed: tuple[str, ...] = ()
    held: tuple[StatedLicence, ...] = ()
    #: The source outcomes of the files that gave no claim and of the values
    #: passed over (:mod:`pitloom.extract._license_root_outcomes`).
    outcomes: tuple[SourceOutcome, ...] = ()
    #: Whether a licence file that was not read leaves the licence open.
    is_open: bool = False


def _passed_over(read: RootRead, *, concluded: bool) -> bool:
    """Whether *read*, which is not unsettled, declares no licence and is
    left out beside one that does: a value that names none
    (``Dual``; ruled 2026-12-08), or a text that only names some once
    one is *concluded*. A text of several licences and one not read are
    not: nothing told what they say."""
    if read.declares:
        return False
    outcome = read.statement.outcome
    return outcome == NO_MATCH or read.is_value or (concluded and outcome in NAMING)


def _caller_concluded(metadata: ProjectMetadata) -> RootLicence | None:
    """The licence a library caller concludes, which no reader sets."""
    value = metadata.license_concluded
    if value is None or classify_license(value, warn=False) is None:
        return None
    entry = metadata.provenance.get(CONCLUDED_KEY)
    if not entry:
        argument = LICENCE_ARGUMENTS[CONCLUDED_KEY]
        entry = claims_entry(caller_claim(CONCLUDED_KEY, argument=argument))
    return RootLicence(value, entry)


def _files_of(
    metadata: ProjectMetadata, main: RootRead | None
) -> tuple[list[RootRead], list[RootRead]]:
    """What each project file says; and those apart from *main*, the
    metadata's statement: a file whose text *main* holds is one with it."""
    # an id both state is two statements; a whole text both hold is one
    is_text = main is not None and main.statement.written is None
    words = same_words(main.text) if main is not None and is_text else None
    read = (
        read_alone(carried, beside_stated=main is not None)
        for carried in metadata.stated_licences
        if is_project_file(carried)
    )
    beside = [] if main is None else [main, *other_metadata(main, metadata)]
    named = [e for r in beside if (e := r.statement.expression) is not None]
    files = with_changed_texts([r for r in read if r is not None], named)
    stated = [r.statement for r in beside]
    for carried in metadata.stated_licences:  # a list of classifiers is not in it
        if not isinstance(carried.text, str):
            stated += each_statement(carried)
    files = as_named(without_gpl_of_lgpl(files, stated), stated)
    return files, [r for r in files if same_words(r.text) != words]


def _first_named(stated: Sequence[RootRead]) -> str | None:
    """The first expression of those *stated*, else the first licence that
    one declares."""
    # a licence before a family (``BSD License``), which is none
    names = [r.statement.expression for r in stated if r.statement.expression]
    names += [r.licence.value for r in stated if r.declares]
    return next(iter(names), None)


def _declared_of(
    heard: Heard, metadata: ProjectMetadata, *, concluded: bool, recorded: set[str]
) -> tuple[list[RootRead], list[RootRead]]:
    """Those *heard* that are declared, the values passed over left out
    and said, with the other statements of the *metadata* that are in no
    conflict (*recorded*); and all those said. Each of several classifiers
    is declared, whatever it names."""
    main, listed, stated = heard.main, heard.listed, heard.stated
    named = _first_named(stated)
    if listed:
        named = ", ".join(r.licence.value for r in listed)
    main_text = "" if main is None else same_words(main.text)
    of_list = set(listed)
    kept = [r for r in stated if r.declares or r is main or r.is_value or r in of_list]
    # nothing gives way when none names a licence, but the value taken is said
    instead = main.licence.value if named is None and main and main.is_value else named
    if instead is None:
        return kept, []
    passed = (
        []
        if named is None
        else [
            r
            for r in stated
            if r not in of_list
            # the text of a file the metadata names gives no way to a file
            and not (r.is_named_text and r is heard.settled)
            and not is_unsettled(r, stated)
            and _passed_over(r, concluded=concluded)
        ]
    )
    unheard = [
        r
        for r in heard.others
        if r.is_value
        and same_words(r.text) != main_text
        and r.names not in recorded
        and not (r.is_broken or (is_of_caller(r, metadata) and is_unsettled(r, kept)))
    ]
    # a value one of the classifiers states too is declared by it
    values = {r.licence.value.casefold() for r in listed}
    said = [r for r in [*passed, *unheard] if r.licence.value.casefold() not in values]
    say_passed_over(said, instead, metadata.name)
    return apart_from(kept, passed), said


def _beside_custom(
    chosen: tuple[list[RootRead], list[RootRead]],
    custom: Sequence[RootRead],
    project: str,
) -> tuple[list[RootRead], list[RootRead]]:
    """What *project* declares when *custom*, its files' own texts, are its
    licence, and what is passed over, of those *chosen* before
    (:func:`_declared_of`): the ones declared that hold one of these texts or
    that of a ``license.file`` table, then the other texts. The rest give way
    to the first text."""
    declared, over = chosen
    if not custom:
        return chosen
    refs = {text_ref(read.licence.value) for read in custom}
    same: dict[str, RootRead] = {}
    other: list[RootRead] = []
    for read in declared:
        ref = text_ref(read.licence.value)
        if ref in refs or read.is_named_text:
            same.setdefault(ref, read)
        else:
            other.append(read)
    say_passed_over(other, text_ref(custom[0].licence.value), project)
    for read in custom:
        same.setdefault(text_ref(read.licence.value), read)
    return list(same.values()), [*over, *other]


def _alone(metadata: ProjectMetadata) -> tuple[RootLicence, ...]:
    """The licence of *metadata* that no statement gives: a file's own text
    or placeholder, with nothing beside it."""
    name, entry = metadata.license_name, settled_entry(metadata)
    return (RootLicence(name, entry),) if entry and name and name.strip() else ()


def _carried(
    reads: Sequence[RootRead], metadata: ProjectMetadata
) -> tuple[StatedLicence, ...]:
    """The statements of *metadata* that *reads* are of."""
    sources = [read.source for read in reads]
    return tuple(s for s in metadata.stated_licences if s.source in sources)


def _outcome(
    declared: Sequence[RootRead],
    settled: RootLicence | None,
    heard: Heard,
    metadata: ProjectMetadata,
    convention: Convention | None,
) -> Outcome:
    """What the SBOM holds, for the lines of the files: what is *declared* as
    it is written, and the licence *settled* (concluded, or a caller's). With
    none, the files that are why, by *convention*; ``None`` when no file is
    (a conflict within the metadata, several classifiers)."""
    held = [r.text for r in declared if not r.declares]
    if not declared:
        held = [one.value for one in _alone(metadata)]
    given = outcome_of(held, value_of(settled), (*heard.stated, *heard.others))
    given = given._replace(package=f"{metadata.name} {metadata.version}")
    if settled is not None:
        return given
    if convention is None:
        return with_blocking(given, heard.stated, None)
    return with_blocking(
        given,
        heard.stated,
        lambda r: conclude_from(r, heard.settled, metadata, convention),
    )


def _heard_with_conflicts(
    main: RootRead | None, apart: Sequence[RootRead], metadata: ProjectMetadata
) -> tuple[Heard, Sequence[FieldConflict]]:
    """:func:`~pitloom.extract._license_root_heard.heard_of`, with the
    conflicts of the metadata its reader found, else the one of two of its
    statements, if any."""
    conflicts = metadata.field_conflicts.get(DECLARED_KEY, ())
    heard, found = heard_of(main, apart, metadata, conflicts)
    return heard, conflicts if found is None else (found,)


def _noted(
    declared: Sequence[RootRead],
    settled: RootLicence | None,
    left_out: tuple[str, ...],
    caller: RootLicence | None,
) -> tuple[tuple[RootLicence, ...], RootLicence | None]:
    """The licences *declared* and the one *settled*, the classifiers *left_out*
    named by the one Pitloom concludes, else by the first declared."""
    licences = [r.licence._replace(is_classifier=r.classified) for r in declared]
    if left_out and settled is not None and caller is None:
        settled = noted(settled, left_out)
    elif left_out:
        licences[0] = noted(licences[0], left_out)
    return tuple(licences), settled


def _only_a_text(metadata: ProjectMetadata, caller: RootLicence | None) -> RootLicences:
    """The licences of *metadata* whose name is a file's text or placeholder,
    with nothing beside it but what the *caller* concludes."""
    texts = disputed_texts(metadata.field_conflicts.get(DECLARED_KEY, ()))
    return RootLicences(_alone(metadata), caller, disputed=texts)


def _say_differing(
    said: Statements,
    licences: RootLicences,
    heard: Heard,
    files: Sequence[RootRead],
    metadata: ProjectMetadata,
    recorded: set[str],
) -> RootLicences:
    """The *licences* of *metadata*, once the one line of a licence file that
    differs is said: from its metadata (:func:`say_differing_file`), else, where
    their record says that they differ and no conflict within the metadata is
    *recorded*, from another file (:func:`say_differing_files`)."""
    if not said.disagree:
        return licences
    held = [r for r in files if r.source not in [one.source for one in heard.stated]]
    apart_by = partial(disagree_beside, heard.listed, caller=None)
    own = callers_own(said.declared, metadata)
    if say_differing_file(own, held, metadata.name, recorded, apart_by):
        return licences
    record = licences.record
    differ = record is not None and record.no_conclusion == NO_CONCLUSION_DIFFERS
    differ = differ or any(r.is_of_file and is_named_alone(r) for r in own)
    if differ and not recorded:
        say_differing_files(own, held, metadata.name, heard.listed)
    return licences


def _say_and_record(
    declared: Sequence[RootRead],
    passed: Sequence[RootRead],
    files: Sequence[RootRead],
    given: Outcome,
    metadata: ProjectMetadata,
) -> tuple[SourceOutcome, ...]:
    """The line of each changed licence text *declared* for *metadata* and of
    each of its licence *files*, true to what the SBOM holds (*given*), and the
    source outcomes of those that gave no claim
    and of the values *passed* over."""
    named = metadata.license_table_file
    say_metadata_text([*declared, *passed], files, given, named)
    tried = metadata.licence_files_tried
    files = say_files(files, given, named, tried)
    return licence_outcomes(passed, files, given, tried, named)


def _with_record(
    said: Statements,
    left_out: tuple[str, ...],
    metadata: ProjectMetadata,
    differ: Sequence[FieldConflict],
    outcomes: tuple[SourceOutcome, ...],
) -> RootLicences:
    """The licences declared for *metadata*, the *outcomes* and the record of all
    *said*; the classifiers *left_out* named, conflicts (*differ*) masked."""
    caller = _caller_concluded(metadata)
    licences, concluded = _noted(said.declared, said.concluded, left_out, caller)
    texts = [one.value for one in (*licences, concluded) if one is not None]
    disputed = disputed_texts(differ, texts if said.disagree else ())
    record, named = licence_record(said), (metadata.name, metadata.version)
    outcomes += ungraded_package(record, said.declared, named)
    return RootLicences(licences, concluded, record, disputed, outcomes=outcomes)


def read_root_licences(
    metadata: ProjectMetadata,
    convention: Convention = DEFAULT_CONVENTION,
    *,
    hold_own_text: bool = False,
) -> RootLicences:
    """The licences of the main package of *metadata*
    (:class:`RootLicences`), each statement read alone. A file whose text
    is the metadata's own (a ``file`` table, a ``License`` header) is one
    statement with it. Nothing is concluded beside a value that names a
    licence and not which, nor of a package with a licence file that was not read
    (:func:`~pitloom.extract._license_unread.leaves_unread`), nor when two
    statements of the metadata differ:
    that conflict is recorded, and only the settled one is declared.
    *convention* names the variant concluded where none is stated
    (``license-variant``).

    With no licence named by any statement, a licence file's own words are the
    licence declared (:func:`custom_texts`). *hold_own_text*: another source is
    asked first, so these files are given back (:attr:`RootLicences.held`), unsaid.

    Says one ``INFO:`` for each licence whose variant a text leaves open
    (:func:`say_open_variants`), for each stated value or list passed over and
    for each licence file read (:func:`say_files`), and one ``WARNING:`` where a
    classifier or a file differs, or a caller's licence is not used.

    A file or a value that gave no claim has its source outcome in the result
    (:func:`~pitloom.extract._license_root_outcomes.licence_outcomes`)."""
    main = named_for_caller(metadata_read(metadata), metadata)
    files, apart = _files_of(metadata, main)
    heard, differ = _heard_with_conflicts(main, apart, metadata)
    recorded = licences_recorded(differ)
    # no variant is told, and nothing concluded, of a conflict or a list
    told = None if recorded or heard.listed else convention
    concluded = None
    heard = heard._replace(
        is_open=leaves_unread((*files, *heard.stated, *heard.others), metadata)
    )
    if told is not None and not heard.is_open:
        concluded = conclude_from(heard.stated, heard.settled, metadata, told)
    caller = _caller_concluded(metadata)
    say_open_variants(
        (r.statement for r in (*heard.stated, *heard.others)),
        licence_of(value_of(caller or concluded) or ""),
        convention,
    )
    declared, over = _declared_of(
        heard, metadata, concluded=concluded is not None, recorded=recorded
    )
    concluded = caller or concluded
    custom = (
        custom_texts(apart, declared) if caller is None and told is not None else []
    )
    if custom and hold_own_text:
        files = [r for r in files if r not in custom]
        say_files(files, NOTHING_HELD)
        outcomes = licence_outcomes(
            (),
            files,
            _outcome(declared, None, heard, metadata, told),
            metadata.licence_files_tried,
        )
        return RootLicences(
            held=_carried(custom, metadata), outcomes=outcomes, is_open=heard.is_open
        )
    declared, over = _beside_custom((declared, over), custom, metadata.name)
    outcomes = _say_and_record(
        declared,
        over,
        files,
        _outcome(declared, concluded, heard, metadata, told),
        metadata,
    )
    if not declared and metadata.license_name:
        # said here too, in no record: nothing is declared beside them
        passed_lists(main, heard, metadata, declared, recorded)
        return _only_a_text(metadata, caller)._replace(
            outcomes=outcomes, is_open=heard.is_open
        )
    say_caller_unused(declared, over, concluded, metadata)
    said = Statements(
        declared,
        heard.stated,
        kept=heard.settled or main,
        nameless=[r for r in apart_from(heard.stated, declared) if r.is_value],
        concluded=concluded,
        disagree=disagree_beside(heard.listed, declared, caller),
    )
    said = with_metadata(
        said,
        metadata,
        heard.reads_after(main),
        differ,
        heard.left_out,
        passed_lists(main, heard, metadata, declared, recorded),
    )
    return _say_differing(
        said,
        _with_record(said, heard.left_out, metadata, differ, outcomes)._replace(
            is_open=heard.is_open
        ),
        heard,
        files,
        metadata,
        recorded,
    )
