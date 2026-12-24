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

import logging
from collections.abc import Collection, Iterable, Sequence
from typing import Final, NamedTuple

from pitloom.core.field_conflict import (
    FieldConflict,
    conflict_candidates,
    none_selected,
)
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.license_text_ref import text_ref
from pitloom.core.project import ProjectMetadata
from pitloom.extract._license_claims_conflict import conclusion_claims
from pitloom.extract._license_classify import classify_license, is_broken_expression
from pitloom.extract._license_conclude import (
    DEFAULT_CONVENTION,
    RELATION_UNKNOWN,
    STATEMENTS_DIFFER,
    Conclusion,
    Convention,
    conclude,
)
from pitloom.extract._license_relation import (
    names_no_licence,
    states_proprietary,
)
from pitloom.extract._license_root_conflict import (
    is_said,
    metadata_conflicts,
    say_file_conflict,
)
from pitloom.extract._license_root_files import custom_texts, say_files
from pitloom.extract._license_root_list import (
    Standing,
    noted,
    standing_licences,
)
from pitloom.extract._license_root_read import (
    CONCLUDED_KEY,
    DECLARED_KEY,
    RootLicence,
    RootRead,
    is_project_file,
    metadata_read,
    read_alone,
    same_words,
    subject_of,
)
from pitloom.extract._license_root_variant import say_open_variants, variant_beside
from pitloom.extract._license_statement import (
    NEAR_MISS,
    NO_MATCH,
    NOTICE,
    TIE,
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_words import names_another_licence, respelled
from pitloom.extract.project._field_agreement import add_conflict
from pitloom.messages import emit
from pitloom.messages.metadata import METADATA_NO_EFFECT_NO_LICENSE_NAMED

log = logging.getLogger(__name__)

__all__ = ["CONCLUDED_KEY", "DECLARED_KEY", "RootLicence", "RootLicences"]
__all__ += ["read_root_licences"]

#: The outcomes of a text that names licences and declares none: once a
#: licence is concluded beside it, the text itself is no licence.
_NAMING: Final = frozenset({NOTICE, TIE, NEAR_MISS})


class RootLicences(NamedTuple):
    """The licences of the main package: each one *declared*, the metadata's
    first, then the files' in their order; the one *concluded*, or ``None``;
    *conflict*, whether they are several and disagree; *metadata_conflicts*,
    statements of the metadata that differ and no reader compared."""

    declared: tuple[RootLicence, ...] = ()
    concluded: RootLicence | None = None
    conflict: bool = False
    metadata_conflicts: tuple[FieldConflict, ...] = ()

    def conflicts_in(self, metadata: ProjectMetadata) -> ProjectMetadata:
        """*metadata* with :attr:`metadata_conflicts`, if any; a
        conflict whose kept value is none of :attr:`declared` (``Dual``,
        passed over beside a licence file) keeps neither."""
        found = self.metadata_conflicts
        if not found and not metadata.field_conflicts.get(DECLARED_KEY):
            return metadata
        held = metadata.replace_with_fresh_containers()
        for one in found:
            add_conflict(held, DECLARED_KEY, one)
        declared = {_licence_of(licence.value) for licence in self.declared}
        held.field_conflicts[DECLARED_KEY] = tuple(
            one if _keeps_one_of(one, declared) else none_selected(one)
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


def _is_unsettled(read: RootRead, stated: Sequence[RootRead]) -> bool:
    """Whether *read*, one of *stated*, names licences and not which: a
    broken expression, or a value naming another licence than those
    declared (``GPL`` beside an MIT file)."""
    declared = [r.statement for r in stated if r.declares]
    return read.is_broken or (
        read.is_value and names_another_licence(read.statement, declared)
    )


def _passed_over(read: RootRead, *, concluded: bool) -> bool:
    """Whether *read*, which is not unsettled, declares no licence and is
    left out beside one that does: a value that names none
    (``Dual``; ruled 2026-12-08), or a text that only names some once
    one is *concluded*. A text of several licences and one not read are
    not: nothing told what they say."""
    if read.declares:
        return False
    outcome = read.statement.outcome
    return outcome == NO_MATCH or read.is_value or (concluded and outcome in _NAMING)


def _concluded_licence(
    statements: Sequence[LicenseStatement], conclusion: Conclusion
) -> RootLicence | None:
    """The licence of *conclusion*, with the entry of its claim; ``None``
    when nothing is concluded."""
    if conclusion.expression is None:
        return None
    claims = conclusion_claims(statements, conclusion).claims
    return RootLicence(conclusion.expression, claims_entry(claims[-1]))


def _caller_concluded(metadata: ProjectMetadata) -> RootLicence | None:
    """The licence a library caller concludes, which no reader sets."""
    value = metadata.license_concluded
    if value is None or classify_license(value, warn=False) is None:
        return None
    entry = metadata.provenance.get(CONCLUDED_KEY)
    return RootLicence(value, entry or claims_entry(caller_claim(CONCLUDED_KEY)))


def _value_of(licence: RootLicence | None) -> str | None:
    return None if licence is None else licence.value


def _licence_of(value: str) -> str:
    """The licence *value* reads as, else *value*: two spellings of one
    licence are one side of a conflict."""
    read = read_statement(value, StatementSource(DECLARED_KEY))
    return value.strip() if read is None or read.expression is None else read.expression


def _keeps_one_of(conflict: FieldConflict, licences: set[str]) -> bool:
    """Whether the licence *conflict* keeps, its first candidate as it is
    written, is one of *licences*."""
    kept = _kept_by([conflict])
    return kept is not None and _licence_of(kept) in licences


def _values(conflicts: Iterable[FieldConflict]) -> list[str]:
    """Each value *conflicts* list, as written, the one kept first."""
    return [str(one["value"]) for one in conflict_candidates(conflicts)]


def _recorded(conflicts: Iterable[FieldConflict]) -> set[str]:
    """The licences *conflicts*, between two sources of the project's
    metadata, list."""
    return {_licence_of(value) for value in _values(conflicts)}


def _is_recorded(value: str, recorded: Iterable[str]) -> bool:
    """Whether *value* is one *recorded*, the values of a conflict, or one of
    the names, some with a comma, that such a value joins."""
    licence, name = _licence_of(value), f", {value}, "
    return any(licence == _licence_of(one) or name in f", {one}, " for one in recorded)


def _kept_by(conflicts: Iterable[FieldConflict]) -> str | None:
    """The value the first of *conflicts* keeps; ``None`` with none."""
    return next(iter(_values(conflicts)), None)


def _names_no_one(statement: LicenseStatement) -> bool:
    """Whether *statement*, a value, is no one licence and no family."""
    unread = names_no_licence(statement) or is_broken_expression(
        statement.written or ""
    )
    return statement.expression is None and unread


def _disagree(declared: Sequence[RootRead], caller: RootLicence | None) -> bool:
    """Whether the licences *declared*, and the one the *caller* concludes,
    differ or cannot be compared. A text that declares none is no side, but
    for a broken expression and for one of several values naming none."""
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


def _say_differing_file(
    listed: Sequence[RootRead],
    declared: Sequence[RootRead],
    project: str,
    recorded: Collection[str],
) -> None:
    """Say that the first file of *declared* whose licence differs from the
    metadata's does; nothing when only files differ from each other, nor of a
    licence that a conflict within the metadata names (*recorded*), in a more
    or a less precise form."""
    stated = [r for r in declared if not r.is_of_file]
    for read in declared:
        if not (stated and read.is_of_file) or is_said(read, recorded):
            continue
        if _disagree_beside(listed, [*stated, read], None):
            say_file_conflict(stated, read, project)
            return


def _say_passed_over(passed: Iterable[RootRead], instead: str, project: str) -> None:
    """One ``INFO:`` for each value *passed* over for the licence *instead*
    of *project*; a licence file has a line of its own (``say_files``)."""
    for read in passed:
        if read.statement.path is not None:
            continue
        key = f"licence-passed-over|{project}|{read.shown}|{read.licence.value}"
        emit(
            log,
            METADATA_NO_EFFECT_NO_LICENSE_NAMED,
            logging.INFO,
            once=key.casefold(),
            **subject_of(read),
            field=DECLARED_KEY,
            license=read.licence.value,
            expression=instead,
        )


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


def _conclude_from(
    stated: Sequence[RootRead],
    settled: RootRead | None,
    metadata: ProjectMetadata,
    convention: Convention,
) -> RootLicence | None:
    """The licence Pitloom concludes from *stated*, a variant none states by
    *convention*; *settled*, the one of the metadata's sources among them."""
    if any(_is_unsettled(r, stated) for r in stated):
        return None
    statements = [r.statement for r in stated]
    variant = None if settled is None else variant_beside(settled, metadata)
    if variant is not None:
        statements.append(variant)
    # ``GNU GPLv3+`` beside the text of version 3
    again = (respelled(r.statement) for r in stated if r.is_value)
    statements += [one for one in again if one is not None]
    return _concluded_licence(statements, conclude(statements, convention=convention))


class _Heard(NamedTuple):
    """The statements that stand for a package's licence."""

    #: The metadata's statement; ``None`` when it is silent, or several.
    main: RootRead | None
    #: The licences of several classifiers, each on its own, that of the
    #: field they are beside first.
    listed: tuple[RootRead, ...]
    #: What else the metadata states.
    others: tuple[RootRead, ...]
    #: Those that stand and the files', each read beside the others.
    stated: list[RootRead]
    #: The names of the classifiers that an expression replaces.
    left_out: tuple[str, ...] = ()


def _heard(
    main: RootRead | None,
    apart: Sequence[RootRead],
    metadata: ProjectMetadata,
    kept: str | None,
) -> _Heard:
    """The statements that stand for the *metadata*'s licence *main*
    (:func:`~pitloom.extract._license_root_list.standing_licences`), with the
    files *apart* from it; *kept* is the value a conflict between its sources
    keeps."""
    held = Standing() if main is None else standing_licences(main, metadata, kept)
    stated = [r for r in (held.one, *held.listed, *apart) if r is not None]
    stated = [r.beside([*stated, *held.others]) for r in stated]
    first = None if held.one is None else stated[0]
    listed = tuple(stated[: len(held.listed)])
    return _Heard(first, listed, held.others, stated, held.left_out)


def _declared_of(
    heard: _Heard, project: str, *, concluded: bool, recorded: Sequence[str]
) -> list[RootRead]:
    """Those *heard* that are declared, the values passed over left out
    and said, with those of the *project*'s other statements that are in no
    conflict (*recorded*). Each of several classifiers is declared, whatever
    it names."""
    main, listed, stated = heard.main, heard.listed, heard.stated
    # a licence before a family (``BSD License``), which is none
    names = [r.statement.expression for r in stated if r.statement.expression]
    names += [
        r.licence.value
        for r in stated
        if r.declares and not states_proprietary(r.statement)
    ]
    named = next(iter(names), None)
    if listed:
        named = ", ".join(r.licence.value for r in listed)
    main_text = None if main is None else main.text
    declared = [r for r in stated if r.declares]
    kept = [r for r in stated if r.declares or r is main or r.is_value or r in listed]
    unheard = [
        r
        for r in heard.others
        if r.is_value
        and r.text != main_text
        and not _is_recorded(r.licence.value, recorded)
        and not _is_unsettled(r, declared)
    ]
    if named is None:
        if main is not None and (main.is_broken or main.declares or recorded):
            _say_passed_over(unheard, main.licence.value, project)
        return kept
    passed = [
        r
        for r in stated
        if r not in listed
        and not _is_unsettled(r, stated)
        and _passed_over(r, concluded=concluded)
    ]
    # a value one of the classifiers states too is declared by it
    values = {r.licence.value.casefold() for r in listed}
    said = (r for r in [*passed, *unheard] if r.licence.value.casefold() not in values)
    _say_passed_over(said, named, project)
    return [r for r in kept if r not in passed]


def _beside_custom(
    declared: Iterable[RootRead], custom: Sequence[RootRead], project: str
) -> list[RootRead]:
    """What *project* declares when *custom*, its files' own texts, are its
    licence: the ones of *declared* that hold one of these texts (a ``file``
    table's), then the other texts. The rest give way to the first text."""
    refs = {text_ref(read.licence.value) for read in custom}
    same: dict[str, RootRead] = {}
    other: list[RootRead] = []
    for read in declared:
        ref = text_ref(read.licence.value)
        if ref in refs:
            same.setdefault(ref, read)
        else:
            other.append(read)
    _say_passed_over(other, text_ref(custom[0].licence.value), project)
    for read in custom:
        same.setdefault(text_ref(read.licence.value), read)
    return list(same.values())


def _alone(metadata: ProjectMetadata) -> tuple[RootLicence, ...]:
    """The licence of *metadata* that no statement gives: a file's own text
    or placeholder, with nothing beside it."""
    name, entry = metadata.license_name, metadata.provenance.get(DECLARED_KEY)
    return (RootLicence(name, entry),) if entry and name and name.strip() else ()


def read_root_licences(
    metadata: ProjectMetadata, convention: Convention = DEFAULT_CONVENTION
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
custom_texts`).

    Says one ``INFO:`` for each licence whose variant a text leaves open
    (:func:`~pitloom.extract._license_root_variant.say_open_variants`), for
    each stated value passed over
    (``metadata-no-effect/no-license-named``) and for each licence file read
    (:func:`~pitloom.extract._license_root_files.say_files`), and
    one ``WARNING:`` for a licence and a classifier that differ
    (``metadata-conflict``), and for the metadata and a file that do
    (``license-conflict/license-file``)."""
    main = metadata_read(metadata)
    files, apart = _files_of(metadata, main)
    conflicts = metadata.field_conflicts.get(DECLARED_KEY, ())
    found: tuple[FieldConflict, ...] = ()
    if main is not None:
        found = metadata_conflicts(main, metadata, _values(conflicts))
    conflicts = (*conflicts, *found)
    recorded = _recorded(conflicts)
    heard = _heard(main, apart, metadata, _kept_by(conflicts))
    concluded = None
    if not recorded and not heard.listed:
        concluded = _conclude_from(heard.stated, heard.main, metadata, convention)
    caller = _caller_concluded(metadata)
    say_open_variants(
        (r.statement for r in (*heard.stated, *heard.others)),
        _value_of(caller or concluded),
    )
    declared = _declared_of(
        heard,
        metadata.name,
        concluded=concluded is not None,
        recorded=_values(conflicts),
    )
    custom: list[RootRead] = []
    if caller is None and not heard.listed and not recorded:
        custom = custom_texts(apart, declared)
    if custom:
        declared = _beside_custom(declared, custom, metadata.name)
    say_files(files, _value_of(concluded), custom)
    if not declared and metadata.license_name:
        return RootLicences(_alone(metadata), caller)
    values = {_licence_of(r.licence.value) for r in declared}
    licences = [r.licence for r in declared]
    if heard.left_out and concluded is not None and caller is None:
        concluded = noted(concluded, heard.left_out)
    elif heard.left_out:
        licences[0] = noted(licences[0], heard.left_out)
    conflict = not (recorded and values <= recorded) and _disagree_beside(
        heard.listed, declared, caller
    )
    if conflict:
        _say_differing_file(heard.listed, declared, metadata.name, _values(conflicts))
    return RootLicences(tuple(licences), caller or concluded, conflict, found)
