# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""One source's licence of the main package, read alone: the settled one of
the project's metadata, its other statements, a project file's.

See also: :mod:`pitloom.extract._license_root` (what is declared and
concluded of them) and :mod:`pitloom.extract._license_root_conflict` (two
statements of the metadata that differ).
"""

from __future__ import annotations

import functools
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import Any, Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ReadEntry
from pitloom.core.claim_entry import claims_entry
from pitloom.core.invocation import caller_claim
from pitloom.core.license_text_ref import same_words
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license import stating_file
from pitloom.extract._license_claims import statement_claims
from pitloom.extract._license_classify import (
    classify_license,
    is_broken_expression,
    is_sentence,
    is_weak_licence,
)
from pitloom.extract._license_compare import as_classified, told_beside
from pitloom.extract._license_detect import member_file
from pitloom.extract._license_entries import (
    LicenceOrigin,
    matched_licence_entry,
    stated_licence_entry,
    with_match,
)
from pitloom.extract._license_family_name import is_name_alone
from pitloom.extract._license_further_terms import has_terms_outside, read_with_terms
from pitloom.extract._license_gnu_names import respelled
from pitloom.extract._license_reading import (
    is_classifier_list,
    is_of_file_table,
    licence_text,
    statement_of,
)
from pitloom.extract._license_relation import (
    statement_family,
    states_proprietary,
    texts_hold_all,
)
from pitloom.extract._license_statement import (
    NO_MATCH,
    NOT_READ,
    SEVERAL_TEXTS,
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_text_length import matching_cap
from pitloom.extract._license_words import tells_a_licence
from pitloom.extract._license_written_id import looks_like_license_id
from pitloom.messages.files import Cap

__all__ = [
    "CONCLUDED_KEY",
    "DECLARED_KEY",
    "LICENCE_ARGUMENTS",
    "RootLicence",
    "RootRead",
    "apart_from",
    "is_project_file",
    "agrees_by_texts",
    "expression_of",
    "holds_all_named",
    "leaving_open",
    "licence_of",
    "metadata_read",
    "other_metadata",
    "read_alone",
    "settled_licence",
    "subject_of",
    "read_beside",
]

#: The provenance keys of the main package's two licences.
DECLARED_KEY: Final = "license"
CONCLUDED_KEY: Final = "license_concluded"
#: The argument by which a library caller gives the licence of each key.
LICENCE_ARGUMENTS: Final[Mapping[str, str]] = MappingProxyType(
    {DECLARED_KEY: "license_name", CONCLUDED_KEY: "license_concluded"}
)


class RootLicence(NamedTuple):
    """One licence of the main package: its *value*, as the element builder
    takes it, and the provenance *entry* of its source; *is_classifier*,
    whether the value is the name of a ``License ::`` classifier."""

    value: str
    entry: str
    is_classifier: bool = False

    @property
    def is_text_of_file(self) -> bool:
        """Whether it is what a licence file holds, and no expression: the file has a
        line that shows it, a dependency's with ``-v`` only
        (:func:`~pitloom.extract._license_root_files.say_files`)."""
        read = classify_license(self.value, warn=False)
        if read is None or read.kind != "text":
            return False
        source = _claim_source(self.entry)
        if source is None or source.kind != cm.KIND_PACKAGE_FILE:
            return is_of_file_table(source)
        return source.location is None


def licence_of(value: str) -> str:
    """The licence *value* reads as, else *value*: two spellings of one
    licence are one side of a conflict."""
    read = read_statement(value, StatementSource(DECLARED_KEY))
    return value.strip() if read is None or read.expression is None else read.expression


@dataclass(frozen=True)
class RootRead:
    """One statement read alone, and the licence it declares when it
    declares one."""

    statement: LicenseStatement
    licence: RootLicence
    #: What a message names as its source.
    shown: str
    #: The text as carried, for :func:`same_words`.
    text: str
    source: cm.SourceRef | None = None
    #: Whether it is a classifier, for :func:`as_classified`.
    classified: bool = False
    #: The dependency it is of; ``None`` for the main package.
    package: str | None = None
    #: Whether it is the lines of a ``License`` header of the main package, where a
    #: build backend writes the text of a file.
    is_of_header: bool = False
    #: The statement as it was first read, when it reads otherwise beside
    #: another (:meth:`beside`); ``None`` when it does not.
    first: LicenseStatement | None = None
    #: The cap that matching it would go over
    #: (:data:`~pitloom.extract._license_text_length.MATCH_CAPS`), or comparing the
    #: texts of the file, so that the licence the metadata states may be changed in
    #: it (:mod:`pitloom.extract._license_root_changed`).
    over_cap: Cap | None = None

    @property
    def alone(self) -> LicenseStatement:
        """The statement as its source writes it."""
        return self.first or self.statement

    def beside(self, others: Iterable[LicenseStatement]) -> RootRead:
        """It as it reads beside *others*, those that tell it
        (:func:`~pitloom.extract._license_compare.told_beside`)."""
        statement = self.statement
        if self.classified:
            for other in others:
                statement = as_classified(statement, other)
        if statement is self.statement:
            return self
        return replace(self, statement=statement, first=self.alone)

    @functools.cached_property
    def names(self) -> str:
        """The licence its value reads as (:func:`licence_of`)."""
        return licence_of(self.licence.value)

    @property
    def is_of_file(self) -> bool:
        """Whether one of the package's own files says it, not its metadata."""
        return self.source is not None and self.source.kind == cm.KIND_PACKAGE_FILE

    @property
    def declares(self) -> bool:
        """Whether it declares a licence, names a family of licences or is a
        bare ``Proprietary``."""
        found = self.statement
        if found.expression is not None or states_proprietary(found):
            return True
        return statement_family(found) is not None

    @property
    def is_broken(self) -> bool:
        """Whether it is an expression LicenseID cannot read (``MIT OR
        Foo``): what it declares is not known, so it is no conclusion's."""
        written = self.statement.written or ""
        if self.statement.expression is not None or not is_broken_expression(written):
            return False
        # a file's sentence is read as one on two lines is
        return self.statement.path is None or not is_sentence(written)

    @property
    def is_value(self) -> bool:
        """Whether it is a value that names no licence (``Dual``),
        not a file's text: a field's, or a file of one such line."""
        written = self.statement.written or ""
        if self.declares or is_weak_licence(written):
            return False
        if self.statement.path is None:
            return bool(written)
        return looks_like_license_id(written) or self.is_broken

    @property
    def is_of_table(self) -> bool:
        """Whether it is the text of the file a ``license.file`` table names."""
        return is_of_file_table(self.source)

    @property
    def is_named_text(self) -> bool:
        """Whether it is the text of a file the metadata names as the licence,
        in words of its own; not one too long to tell."""
        is_text = self.statement.is_file_text or self.is_of_header
        return is_text and self.statement.outcome == NO_MATCH


def subject_of(read: RootRead) -> dict[str, Any]:
    """What a message about *read* names: its file, or the dependency whose
    metadata states it."""
    if read.package is None:
        return {"file": read.shown}
    return {"package": read.package}


def is_project_file(licence: StatedLicence) -> bool:
    """Whether *licence* is what one of the project's own files says
    (:func:`~pitloom.extract._license_detect.candidate_licence`), not its
    metadata."""
    return licence.source.kind == cm.KIND_PACKAGE_FILE


def read_alone(licence: StatedLicence, *, beside_stated: bool) -> RootRead | None:
    """What *licence*, one source's, says; ``None`` when nothing."""
    statement = statement_of(licence, beside_stated=beside_stated)
    text = licence_text(licence)
    if statement is None or text is None:
        return None
    source = licence.source
    origin = LicenceOrigin(source, package=licence.package)
    if statement.expression is None or statement.written is not None:
        read = RootLicence(text.strip(), stated_licence_entry(origin))
    elif is_project_file(licence):
        read = RootLicence(statement.expression, matched_licence_entry(origin))
    else:
        entry = with_match(stated_licence_entry(origin), text)
        read = RootLicence(statement.expression, entry)
    if is_project_file(licence):
        shown = member_file(source.label, source.container)
    else:
        shown = stating_file(read.entry)
    classified = not isinstance(licence.text, str)
    found = RootRead(statement, read, shown, text, source, classified, licence.package)
    return _with_cap(found)


def _with_cap(read: RootRead) -> RootRead:
    """*read* with the cap its text is over, when it was not matched for it."""
    if read.statement.outcome not in (NO_MATCH, NOT_READ):
        return read
    cap = matching_cap(read.text)
    return read if cap is None else replace(read, over_cap=cap)


def _claim_source(entry: str | None) -> cm.SourceRef | None:
    """The source of the claim *entry* keeps, if it keeps one."""
    return entry.claim.source if isinstance(entry, ReadEntry) else None


def settled_licence(metadata: ProjectMetadata) -> StatedLicence | None:
    """The licence of *metadata* as its source states it, the one
    ``license_name`` is from; ``None`` when no reader carried it."""
    source = _claim_source(metadata.provenance.get(DECLARED_KEY))
    return next((s for s in metadata.stated_licences if s.source == source), None)


def metadata_read(metadata: ProjectMetadata) -> RootRead | None:
    """The settled licence of the project's metadata, ``license_name``;
    ``None`` when the metadata is silent (a licence one of the project's
    files gave is that file's). A text a reader had LicenseID match is read
    again from what was stated, which tells the ids sharing it. A licence
    with no provenance is a library caller's own."""
    name = metadata.license_name
    place = StatementSource("license")
    statement = read_with_terms(name, place)
    if name is None or statement is None or classify_license(name, warn=False) is None:
        return None
    entry = metadata.provenance.get(DECLARED_KEY)
    source = _claim_source(entry)
    carried = settled_licence(metadata)
    if carried is not None and is_project_file(carried):
        return None
    if carried is not None and is_classifier_list(carried):
        statement = statement_of(carried, beside_stated=False) or statement
    text = name
    if carried is not None and isinstance(carried.text, str):
        text = carried.text
        if isinstance(entry, ReadEntry) and entry.claim.method == cm.MATCHED:
            statement = read_with_terms(text, place) or statement
    value = name
    # a licence text carried as written: its licence, as a file's
    matched = statement.written is None and statement.expression and text == name
    if matched:
        value = str(statement.expression)
    if entry is None:
        entry = _caller_entry(statement)
    elif matched:
        entry = with_match(entry, text)
    shown = stating_file(entry)
    classified = carried is not None and not isinstance(carried.text, str)
    licence = RootLicence(value, entry)
    package = None if carried is None else carried.package
    read = RootRead(statement, licence, shown, text, source, classified, package)
    of_file = replace(statement, is_file_text=_is_file_text(read, metadata))
    of_header = _is_of_header(read)
    return _with_cap(replace(read, statement=of_file, is_of_header=of_header))


def _is_of_header(read: RootRead) -> bool:
    is_header = _location(read.source) == "License" and read.package is None
    return is_header and "\n" in read.text.strip()


def _is_file_text(read: RootRead, metadata: ProjectMetadata) -> bool:
    """Whether *read*, the settled licence of *metadata*, holds a file's text:
    a ``license.file`` table's, or that of a file of the package. The name of a
    licence alone (``GPL``) is read as a value."""
    if is_name_alone(read.statement):
        return False
    if is_of_file_table(read.source):
        return True
    words = same_words(read.text)
    same = [
        one
        for one in metadata.stated_licences
        if same_words(licence_text(one) or "") == words
    ]
    if any(is_of_file_table(one.source) for one in same):
        return True
    # a line that tells of no licence (``Dual``) is a value, which gives way
    return any(map(is_project_file, same)) and (
        "\n" in read.text.strip() or tells_a_licence(read.statement)
    )


def _location(source: cm.SourceRef | None) -> str:
    """The one key or header that *source* is at; empty when it has none."""
    place = None if source is None else source.location
    return place if isinstance(place, str) else ""


def other_metadata(main: RootRead, metadata: ProjectMetadata) -> Iterator[RootRead]:
    """The other statements of the project's metadata, each read alone, in
    the order of the sources. A list of classifiers is not one: it names
    several (:mod:`pitloom.extract._license_root_list`)."""
    for carried in metadata.stated_licences:
        several = not isinstance(carried.text, str) and len(carried.text) > 1
        if carried.source == main.source or several or is_project_file(carried):
            continue
        read = read_alone(carried, beside_stated=True)
        if read is not None:
            yield read.beside([main.statement])


def _caller_entry(statement: LicenseStatement) -> str:
    """The entry of *statement*, a licence a library caller gave with no
    provenance: the caller's claim, with how a value was read. A licence
    text is the caller's statement as it is: a claim that something is
    declared holds no match."""
    claim = caller_claim(DECLARED_KEY, argument=LICENCE_ARGUMENTS[DECLARED_KEY])
    if statement.written is not None:
        for read in statement_claims(statement).claims:
            claim = replace(
                claim,
                method=read.method,
                technique=read.technique,
                tool=read.tool,
                change=read.change,
                resolutions=read.resolutions,
                expansions=read.expansions,
            )
    return claims_entry(claim)


def apart_from(reads: Iterable[RootRead], others: Iterable[RootRead]) -> list[RootRead]:
    """Those of *reads* that are none of *others*."""
    held = set(others)
    return [read for read in reads if read not in held]


def read_beside(
    stated: Sequence[RootRead], others: Sequence[RootRead]
) -> list[RootRead]:
    """Each of *stated* as it reads beside the rest and *others*."""
    told = told_beside(one.statement for one in (*stated, *others))
    return [one.beside(told) for one in stated]


def expression_of(read: RootRead) -> str | None:
    """The licence that *read* names, also as a value in a spelling of a GNU name that
    is read once it is abbreviated (``GNU GPLv3``): each rule that asks which licences
    are stated asks for it so."""
    if read.statement.expression is not None or not read.is_value:
        return read.statement.expression
    again = respelled(read.statement)
    return None if again is None else again.expression


def agrees_by_texts(read: RootRead, named: Collection[str]) -> bool:
    """Whether *read*, a file, holds all those *named* (:func:`holds_all_named`), and
    outside its texts no words that restrict: whose licence they limit is not told."""
    return holds_all_named(read, named) and not has_terms_outside(
        read.text, read.statement.candidates
    )


def holds_all_named(read: RootRead, named: Collection[str]) -> bool:
    """Whether *read*, a file, holds several licences, among them the text or
    notice of every licence *named* by the metadata, all compared
    (:attr:`RootRead.over_cap`)."""
    found = read.statement
    return (
        found.outcome == SEVERAL_TEXTS
        and read.over_cap is None
        and texts_hold_all(found.candidates, named)
    )


def leaving_open(stated: Sequence[RootRead]) -> list[RootRead]:
    """*stated*, but for each licence file with the texts of several licences,
    among them the text or notice of every licence the metadata states: it agrees
    with the metadata, and its other texts are of code the package bundles."""
    named = [
        one
        for r in stated
        if not r.is_of_file and (one := expression_of(r)) is not None
    ]
    return [r for r in stated if not r.is_of_file or not agrees_by_texts(r, named)]
