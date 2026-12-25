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
from collections.abc import Iterable, Sequence
from functools import partial
from typing import Final, NamedTuple

from pitloom.core.field_conflict import (
    FieldConflict,
    conflict_candidates,
    none_selected,
)
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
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
    statement_family,
    states_proprietary,
)
from pitloom.extract._license_root_conflict import metadata_conflict
from pitloom.extract._license_root_file import say_differing_file, say_files
from pitloom.extract._license_root_list import (
    Standing,
    noted,
    other_list,
    own_standing,
    say_passed_lists,
    without_replaced,
)
from pitloom.extract._license_root_read import (
    CONCLUDED_KEY,
    DECLARED_KEY,
    RootLicence,
    RootRead,
    is_project_file,
    metadata_read,
    other_metadata,
    read_alone,
    read_beside,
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
from pitloom.extract._license_words import (
    names_another_licence,
    respelled,
    tells_a_licence,
)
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
    *conflict*, whether they are several and disagree; *metadata_conflict*,
    two statements of the metadata that differ and no reader compared."""

    declared: tuple[RootLicence, ...] = ()
    concluded: RootLicence | None = None
    conflict: bool = False
    metadata_conflict: FieldConflict | None = None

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


def _declaring_beside(
    main: RootRead | None, metadata: ProjectMetadata
) -> RootRead | None:
    """The first other statement of the project's metadata that declares a
    licence, when *main*, its settled one, names none (``see LICENSE``
    beside the ``MIT License`` classifier) or a family; a licence before a
    family, which says less."""
    if main is None or main.source is None:
        return None
    is_family = statement_family(main.statement) is not None
    if not is_family and not names_no_licence(main.statement):
        return None
    found = [r for r in other_metadata(main, metadata) if r.declares]
    named = (
        r
        for r in found
        if r.statement.expression is not None or states_proprietary(r.statement)
    )
    return next(named, found[0] if found and not is_family else None)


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
    written, or a name of the classifiers it joins, is one of *licences*."""
    first = next(iter(conflict_candidates([conflict])), None)
    if first is None:
        return False
    kept = str(first["value"])
    names = f", {kept}, "
    return _licence_of(kept) in licences or any(
        f", {one}, " in names for one in licences
    )


def _recorded(conflicts: Iterable[FieldConflict]) -> set[str]:
    """The licences *conflicts*, between two sources of the project's
    metadata, list, also as written: the classifiers of a list, joined, are
    no one licence, whatever LicenseID reads."""
    written = {str(c["value"]) for c in conflict_candidates(conflicts)}
    return written | set(map(_licence_of, written))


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
    if len(set(map(_licence_of, values))) < 2:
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


def _say_passed_over(passed: Iterable[RootRead], instead: str, project: str) -> None:
    """One ``INFO:`` for each value *passed* over for the licence *instead*
    of *project*."""
    for read in passed:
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


def _without_held(
    declared: Sequence[RootRead], held: Sequence[RootRead]
) -> list[RootRead]:
    """*declared* without the metadata's statement that is the whole text of
    a file, one of those *held*: it says what that file does."""
    texts = {same_words(r.text) for r in held}
    return [r for r in declared if same_words(r.text) not in texts]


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
    #: The licences of several classifiers, each on its own.
    listed: tuple[RootRead, ...]
    #: What else the metadata states.
    others: tuple[RootRead, ...]
    #: Those that stand and the files', each read beside the others.
    stated: list[RootRead]
    #: The names of the classifiers that an expression replaces.
    left_out: tuple[str, ...] = ()
    #: The one the licence concluded is of: :attr:`main`, or the licence
    #: beside it when it names none.
    settled: RootRead | None = None


def _declared_of(
    heard: _Heard, project: str, *, concluded: bool, recorded: set[str]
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
    main_text = None if main is None else main.text
    declared = [r for r in stated if r.declares]
    kept = [r for r in stated if r.declares or r is main or r.is_value or r in listed]
    if named is None:
        return kept
    passed = [
        r
        for r in stated
        if r not in listed
        and not _is_unsettled(r, stated)
        and _passed_over(r, concluded=concluded)
    ]
    unheard = [
        r
        for r in heard.others
        if r.is_value
        and r.text != main_text
        and _licence_of(r.licence.value) not in recorded
        and not _is_unsettled(r, declared)
    ]
    # a value one of the classifiers states too is declared by it
    values = {r.licence.value.casefold() for r in listed}
    said = (r for r in [*passed, *unheard] if r.licence.value.casefold() not in values)
    _say_passed_over(said, named, project)
    return [r for r in kept if r not in passed]


def _list_beside(
    main: RootRead, metadata: ProjectMetadata, recorded: set[str]
) -> Standing:
    """The list of another source when *main* names no licence, nor tells of
    one (``GPL``), and is in no conflict (*recorded*)."""
    read = main.statement
    if recorded or not names_no_licence(read) or tells_a_licence(read):
        return Standing()
    return other_list(main, metadata) or Standing()


def _heard(
    settled: RootRead | None,
    apart: Sequence[RootRead],
    metadata: ProjectMetadata,
    conflicts: Sequence[FieldConflict],
) -> tuple[_Heard, FieldConflict | None]:
    """The statements that stand for the licence of the project's *metadata*,
    *settled* or what its source says with its list of classifiers, with the
    files *apart* from it; and the conflict of two statements of the
    metadata, when no reader found one (*conflicts*)."""
    if (main := settled) is None:
        return _Heard(None, (), (), list(apart), ()), None
    said, metadata = metadata, without_replaced(main, metadata)
    beside, found = _declaring_beside(main, metadata), None
    if not conflicts:
        found = metadata_conflict(main, beside, metadata)
    recorded = _recorded(conflicts if found is None else (found,))
    own = Standing()
    # another source that names a licence goes before the list
    if beside is None or main.classified:
        own = own_standing(main, said) or own
    if _licence_of(main.licence.value) in recorded:
        beside = None
    if beside is None and own == Standing():
        own = _list_beside(main, metadata, recorded)
    others = tuple(other_metadata(main, metadata))
    held = {(r.source, r.text) for r in others}
    others += tuple(r for r in own.vague if (r.source, r.text) not in held)
    if own.one not in (None, main) and beside is None:
        main, others = own.one or main, (main, *others)
    if own.listed:
        stated = read_beside([*own.listed, *apart], others)
        others = others if main.classified else (main, *others)
        listed = tuple(stated[: len(own.listed)])
        return _Heard(None, listed, others, stated), found
    if beside is not None and main.declares:
        # a family beside one of its licences, or one it is not told of
        main, beside = beside, None
    stated = [main, *apart] if beside is None else [main, beside, *apart]
    stated = read_beside(stated, others)
    heard = _Heard(stated[0], (), others, stated, own.left_out)
    return heard._replace(settled=beside or stated[0]), found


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

    Says one ``INFO:`` for each licence whose variant a text leaves open
    (:func:`~pitloom.extract._license_root_variant.say_open_variants`), for
    each stated value or list passed over and for each
    file of several licences or of a notice nothing agrees with, and one
    ``WARNING:`` for a licence and a classifier that differ, or a file."""
    main = metadata_read(metadata)
    files, apart = _files_of(metadata, main)
    conflicts = metadata.field_conflicts.get(DECLARED_KEY, ())
    heard, found = _heard(main, apart, metadata, conflicts)
    recorded = _recorded(conflicts if found is None else (found,))
    concluded = None
    if not recorded and not heard.listed:
        concluded = _conclude_from(heard.stated, heard.settled, metadata, convention)
    caller = _caller_concluded(metadata)
    say_open_variants(
        (r.statement for r in (*heard.stated, *heard.others)),
        _licence_of(_value_of(caller or concluded) or ""),
        convention,
    )
    declared = _declared_of(
        heard, metadata.name, concluded=concluded is not None, recorded=recorded
    )
    say_files(files, _value_of(concluded))
    # beside a conflict that a reader found, a source's own list is not compared
    say_passed_lists(
        None if conflicts and not heard.left_out else main, metadata, declared, recorded
    )
    if not declared and metadata.license_name:
        return RootLicences(_alone(metadata), caller)
    values = {_licence_of(r.licence.value) for r in declared}
    licences = [r.licence for r in declared]
    if heard.left_out and concluded is not None and caller is None:
        concluded = noted(concluded, heard.left_out)
    elif heard.left_out:
        licences[0] = noted(licences[0], heard.left_out)
    apart_by = partial(_disagree_beside, heard.listed)
    conflict = not (recorded and values <= recorded) and apart_by(declared, caller)
    if conflict:
        say_differing_file(
            _without_held(declared, [r for r in files if r not in apart]),
            metadata.name,
            recorded,
            partial(apart_by, caller=None),
        )
    return RootLicences(tuple(licences), caller or concluded, conflict, found)
