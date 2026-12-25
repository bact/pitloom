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

from collections.abc import Iterable, Sequence
from functools import partial
from typing import NamedTuple

from pitloom.core.field_conflict import FieldConflict, none_selected
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.license_text_ref import text_ref
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_classify import classify_license, is_broken_expression
from pitloom.extract._license_conclude import (
    DEFAULT_CONVENTION,
    RELATION_UNKNOWN,
    STATEMENTS_DIFFER,
    Convention,
    conclude,
)
from pitloom.extract._license_relation import names_no_licence
from pitloom.extract._license_root_conclude import conclude_from, is_unsettled
from pitloom.extract._license_root_file_conflict import say_differing_file
from pitloom.extract._license_root_files import (
    NAMING,
    Outcome,
    custom_texts,
    outcome_of,
    say_files,
    say_passed_over,
    with_blocking,
)
from pitloom.extract._license_root_heard import Heard, heard_of
from pitloom.extract._license_root_list import noted, say_passed_lists
from pitloom.extract._license_root_read import (
    CONCLUDED_KEY,
    DECLARED_KEY,
    RootLicence,
    RootRead,
    is_project_file,
    metadata_read,
    read_alone,
    same_words,
)
from pitloom.extract._license_root_values import (
    keeps_one_of,
    licence_of,
    licences_recorded,
    value_of,
)
from pitloom.extract._license_root_variant import say_open_variants
from pitloom.extract._license_statement import (
    NO_MATCH,
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract.project._field_agreement import add_conflict

__all__ = ["CONCLUDED_KEY", "DECLARED_KEY", "RootLicence", "RootLicences"]
__all__ += ["read_root_licences"]


class RootLicences(NamedTuple):
    """The licences of the main package: each one *declared*, the metadata's
    first, then the files' in their order; the one *concluded*, or ``None``;
    *conflict*, whether they are several and disagree; *metadata_conflict*,
    two statements of the metadata that differ and no reader compared; *held*,
    the files whose own words are the licence unless a later source names one
    (:func:`read_root_licences`)."""

    declared: tuple[RootLicence, ...] = ()
    concluded: RootLicence | None = None
    conflict: bool = False
    metadata_conflict: FieldConflict | None = None
    held: tuple[StatedLicence, ...] = ()

    def conflicts_in(self, metadata: ProjectMetadata) -> ProjectMetadata:
        """*metadata* with :attr:`metadata_conflict`, if there is one; a
        conflict whose kept value is none of :attr:`declared` (``Dual``,
        passed over beside a licence file) keeps neither."""
        found = self.metadata_conflict
        if found is None and not metadata.field_conflicts.get(DECLARED_KEY):
            return metadata
        held = metadata.replace_with_fresh_containers()
        if found is not None:
            add_conflict(held, DECLARED_KEY, found)
        declared = {licence_of(licence.value) for licence in self.declared}
        held.field_conflicts[DECLARED_KEY] = tuple(
            one if keeps_one_of(one, declared) else none_selected(one)
            for one in held.field_conflicts[DECLARED_KEY]
        )
        return held

    def recorded_in(self, provenance: dict[str, str]) -> dict[str, str]:
        """*provenance*, the main package's, with the entry of the first
        licence declared and of the one concluded; an entry of a licence
        that is neither is left as it is."""
        held = dict(provenance)
        if self.declared:
            held[DECLARED_KEY] = self.declared[0].entry
        if self.concluded is not None:
            held[CONCLUDED_KEY] = self.concluded.entry
        return held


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
    return RootLicence(value, entry or claims_entry(caller_claim(CONCLUDED_KEY)))


def _names_no_one(statement: LicenseStatement) -> bool:
    """Whether *statement*, a value, is no one licence and no family."""
    unread = names_no_licence(statement) or is_broken_expression(
        statement.written or ""
    )
    return statement.expression is None and unread


def _disagree(declared: Sequence[RootRead], caller: RootLicence | None) -> bool:
    """Whether the licences *declared*, and the one the *caller* concludes,
    differ or cannot be compared. Several statements of one value are one,
    in the SBOM too, whatever it names (``BSD``). A text that declares none
    is no side, but for a broken expression and for one of several values
    naming none."""
    values = [r.licence.value for r in declared]
    values += [] if caller is None else [caller.value]
    if len(set(map(licence_of, values))) < 2:
        return False
    if len(declared) > 1 and any(r.is_broken or r.is_value for r in declared):
        return True
    sides = [read.statement for read in declared if read.declares]
    if caller is not None:
        given = read_statement(caller.value, StatementSource(CONCLUDED_KEY))
        if given is not None and sides and _names_no_one(given):
            return True
        sides += [given] if given is not None else []
    return conclude(sides).reason in (STATEMENTS_DIFFER, RELATION_UNKNOWN)


def _disagree_beside(
    listed: Sequence[RootRead], declared: Sequence[RootRead], caller: RootLicence | None
) -> bool:
    """:func:`_disagree`, whichever of *listed*, the classifiers among
    *declared*, is taken: the list does not say which apply."""
    if not listed:
        return _disagree(declared, caller)
    others = [r for r in declared if r not in listed]
    return all(_disagree([r, *others], caller) for r in listed)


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
    files = [r for r in read if r is not None]
    return files, [r for r in files if same_words(r.text) != words]


def _declared_of(
    heard: Heard, project: str, *, concluded: bool, recorded: set[str]
) -> list[RootRead]:
    """Those *heard* that are declared, the values passed over left out
    and said, with those of the *project*'s other statements that are in no
    conflict (*recorded*). Each of several classifiers is declared, whatever
    it names."""
    main, listed, stated = heard.main, heard.listed, heard.stated
    # a licence before a family (``BSD License``), which is none
    names = [r.statement.expression for r in stated if r.statement.expression]
    names += [r.licence.value for r in stated if r.declares]
    named = next(iter(names), None)
    if listed:
        named = ", ".join(r.licence.value for r in listed)
    main_text = "" if main is None else same_words(main.text)
    declared = [r for r in stated if r.declares]
    kept = [r for r in stated if r.declares or r is main or r.is_value or r in listed]
    # nothing gives way when none names a licence, but the value taken is said
    instead = main.licence.value if named is None and main and main.is_value else named
    if instead is None:
        return kept
    passed = (
        []
        if named is None
        else [
            r
            for r in stated
            if r not in listed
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
        and licence_of(r.licence.value) not in recorded
        and not is_unsettled(r, declared)
    ]
    # a value one of the classifiers states too is declared by it
    values = {r.licence.value.casefold() for r in listed}
    said = (r for r in [*passed, *unheard] if r.licence.value.casefold() not in values)
    say_passed_over(said, instead, project)
    return [r for r in kept if r not in passed]


def _beside_custom(
    declared: Iterable[RootRead], custom: Sequence[RootRead], project: str
) -> list[RootRead]:
    """What *project* declares when *custom*, its files' own texts, are its
    licence: the ones of *declared* that hold one of these texts or that of a
    ``license.file`` table, then the other texts. The rest give way to the
    first text."""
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
    return list(same.values())


def _alone(metadata: ProjectMetadata) -> tuple[RootLicence, ...]:
    """The licence of *metadata* that no statement gives: a file's own text
    or placeholder, with nothing beside it."""
    name, entry = metadata.license_name, metadata.provenance.get(DECLARED_KEY)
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
) -> Outcome:
    """What the SBOM holds, for the lines of the files: what is *declared* as
    it is written, and the licence *settled* (concluded, or a caller's)."""
    held = [r.text for r in declared if not r.declares]
    if not declared:
        held = [one.value for one in _alone(metadata)]
    return outcome_of(held, value_of(settled), (*heard.stated, *heard.others))


def _noted(
    declared: Sequence[RootRead],
    settled: RootLicence | None,
    left_out: tuple[str, ...],
    caller: RootLicence | None,
) -> tuple[tuple[RootLicence, ...], RootLicence | None]:
    """The licences *declared* and the one *settled*, the classifiers *left_out*
    named by the one Pitloom concludes, else by the first declared."""
    licences = [r.licence for r in declared]
    if left_out and settled is not None and caller is None:
        settled = noted(settled, left_out)
    elif left_out:
        licences[0] = noted(licences[0], left_out)
    return tuple(licences), settled


def _without_held(
    declared: Sequence[RootRead], held: Iterable[RootRead]
) -> list[RootRead]:
    """*declared* without the metadata's statement that is the whole text of
    a file, one of those *held*: it says what that file does."""
    texts = {same_words(r.text) for r in held}
    return [r for r in declared if same_words(r.text) not in texts]


# pylint: disable-next=too-many-arguments
def _in_conflict(
    declared: Sequence[RootRead],
    caller: RootLicence | None,
    listed: Sequence[RootRead],
    recorded: set[str],
    project: str,
    *,
    held: Iterable[RootRead],
) -> bool:
    """Whether the licences *declared* for *project*, *listed* the classifiers
    among them, and the *caller*'s disagree in more than a conflict already
    *recorded* says; a file that differs from the metadata is said, but for
    those whose whole text the metadata holds (*held*)."""
    values = {licence_of(r.licence.value) for r in declared}
    apart_by = partial(_disagree_beside, listed)
    if (recorded and values <= recorded) or not apart_by(declared, caller):
        return False
    own = _without_held(declared, held)
    say_differing_file(own, project, recorded, partial(apart_by, caller=None))
    return True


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
    licence and not which, nor when two statements of the metadata differ:
    that conflict is recorded, and only the settled one is declared.
    *convention* names the variant concluded where none is stated
    (``license-variant``).

    With no licence named by any statement, a licence file's own words are
    the licence declared (:func:`~pitloom.extract._license_root_files.\
custom_texts`). *hold_own_text*: another source is to be asked first, so
    these files are given back (:attr:`RootLicences.held`) with nothing
    declared, and nothing said of them.

    Says one ``INFO:`` for each licence whose variant a text leaves open
    (:func:`~pitloom.extract._license_root_variant.say_open_variants`), for
    each stated value or list passed over and for each licence file read
    (:func:`~pitloom.extract._license_root_files.say_files`), and one
    ``WARNING:`` for a licence and a classifier that differ, or a file."""
    main = metadata_read(metadata)
    files, apart = _files_of(metadata, main)
    conflicts = metadata.field_conflicts.get(DECLARED_KEY, ())
    heard, found = heard_of(main, apart, metadata, conflicts)
    recorded = licences_recorded(conflicts if found is None else (found,))
    concluded, is_open = None, bool(recorded or heard.listed)
    if not is_open:
        concluded = conclude_from(heard.stated, heard.settled, metadata, convention)
    caller = _caller_concluded(metadata)
    say_open_variants(
        (r.statement for r in (*heard.stated, *heard.others)),
        licence_of(value_of(caller or concluded) or ""),
        convention,
    )
    declared = _declared_of(
        heard, metadata.name, concluded=concluded is not None, recorded=recorded
    )
    custom = custom_texts(apart, declared) if caller is None and not is_open else []
    if custom and hold_own_text:
        say_files([r for r in files if r not in custom], Outcome())
        return RootLicences(held=_carried(custom, metadata))
    if custom:
        declared = _beside_custom(declared, custom, metadata.name)
    given = _outcome(declared, caller or concluded, heard, metadata)
    if caller is None and concluded is None and not is_open:
        given = with_blocking(
            given,
            heard.stated,
            lambda r: conclude_from(r, heard.settled, metadata, convention),
        )
    say_files(files, given, metadata.license_table_file)
    # beside a conflict that a reader found, a source's own list is not compared
    say_passed_lists(
        None if conflicts and not heard.left_out else main, metadata, declared, recorded
    )
    if not declared and metadata.license_name:
        return RootLicences(_alone(metadata), caller)
    licences, concluded = _noted(declared, caller or concluded, heard.left_out, caller)
    return RootLicences(
        licences,
        concluded,
        _in_conflict(
            declared,
            caller,
            heard.listed,
            recorded,
            metadata.name,
            held=(r for r in files if r not in apart),
        ),
        found,
    )
