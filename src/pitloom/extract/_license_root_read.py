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

from licenseid import LicenseDetector

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ReadEntry
from pitloom.core.claim_entry import claims_entry
from pitloom.core.invocation import caller_claim
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license import stating_file
from pitloom.extract._license_changed_words import WordCheck
from pitloom.extract._license_claims import statement_claims
from pitloom.extract._license_classify import (
    classify_license,
    is_broken_expression,
    is_sentence,
    is_weak_licence,
)
from pitloom.extract._license_compare import as_classified, told_beside
from pitloom.extract._license_detect import _looks_like_spdx_license_id, member_file
from pitloom.extract._license_entries import (
    LicenceOrigin,
    matched_licence_entry,
    stated_licence_entry,
    with_match,
)
from pitloom.extract._license_reading import (
    is_classifier_list,
    licence_text,
    statement_of,
)
from pitloom.extract._license_relation import (
    statement_family,
    states_proprietary,
    texts_hold_all,
    texts_name,
)
from pitloom.extract._license_statement import (
    NEAR_MISS,
    NO_MATCH,
    SEVERAL_TEXTS,
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._license_text_match import ask_detector
from pitloom.extract._license_texts_held import checked_among

__all__ = [
    "CONCLUDED_KEY",
    "DECLARED_KEY",
    "LICENCE_ARGUMENTS",
    "RootLicence",
    "RootRead",
    "apart_from",
    "is_project_file",
    "leaving_open",
    "licence_of",
    "metadata_read",
    "other_metadata",
    "read_alone",
    "same_words",
    "settled_licence",
    "subject_of",
    "read_beside",
    "with_changed_text",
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
            return _location(source).endswith(_TABLE_KEY)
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
    #: Whether it is a file's text by the project's metadata: that of a
    #: ``license.file`` table, or a file's own in a ``License`` header.
    is_file_text: bool = False
    #: The statement as it was first read, when it reads otherwise beside
    #: another (:meth:`beside`); ``None`` when it does not.
    first: LicenseStatement | None = None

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
        return _looks_like_spdx_license_id(written) or self.is_broken

    @property
    def is_of_table(self) -> bool:
        """Whether it is the text of the file a ``license.file`` table names."""
        return _location(self.source).endswith(_TABLE_KEY)

    @property
    def is_named_text(self) -> bool:
        """Whether it is the text of a file the metadata names as the licence,
        in words of its own (:attr:`is_file_text`)."""
        return self.is_file_text and self.statement.outcome == NO_MATCH


def subject_of(read: RootRead) -> dict[str, Any]:
    """What a message about *read* names: its file, or the dependency whose
    metadata states it."""
    if read.package is None:
        return {"file": read.shown}
    return {"package": read.package}


def same_words(text: str) -> str:
    """*text* without what a header fold or a line end changes: the text of
    a licence file as a manifest's ``file`` table or a ``License`` header
    holds it is the file's own, one source and not two."""
    return " ".join(text.replace("\ufeff", "").split())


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
    return RootRead(statement, read, shown, text, source, classified, licence.package)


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
    statement = read_statement(name, place)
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
            statement = read_statement(text, place) or statement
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
    return replace(read, is_file_text=_is_file_text(read, metadata))


#: The end of the key of a table that names a licence file.
_TABLE_KEY: Final = "license.file"


def _is_file_text(read: RootRead, metadata: ProjectMetadata) -> bool:
    """Whether *read*, the settled licence of *metadata*, holds a file's text:
    a ``license.file`` table's, that of a file of the package, or the lines
    a build backend wrote in ``License``."""
    words, lines = same_words(read.text), "\n" in read.text.strip()
    place = _location(read.source)
    if place.endswith(_TABLE_KEY) or (
        lines and place == "License" and not read.package
    ):
        return True
    return any(
        same_words(licence_text(one) or "") == words
        for one in metadata.stated_licences
        if (lines and is_project_file(one))
        or _location(one.source).endswith(_TABLE_KEY)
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


def with_changed_text(read: RootRead, named: Collection[str]) -> RootRead:
    """*read*, a licence file; when it holds several texts, and that of a licence
    among those *named* by the metadata has a word changed
    (:func:`~pitloom.extract._license_texts_held.checked_among`), it is a near miss
    of that licence, as it is alone in a file; not when the file has a second copy,
    unchanged, for LicenseID finds one place of a licence. A changed text of another
    licence is of code the package bundles."""
    found = read.statement
    if found.outcome != SEVERAL_TEXTS:
        return read
    for licence in found.candidates:
        if not any(texts_name(one, licence) for one in named):
            continue

        def check(detector: LicenseDetector, licence: str = licence) -> WordCheck:
            return checked_among(detector, read.text, licence, found.candidates)

        words = ask_detector(check, declared=True)
        if words is not None and words.is_changed:
            near = replace(found, outcome=NEAR_MISS, candidates=(licence,), words=words)
            return replace(read, statement=near)
    return read


def leaving_open(stated: Sequence[RootRead]) -> list[RootRead]:
    """*stated*, but for each licence file with the texts of several licences,
    among them the text or notice of every licence the metadata states: it agrees
    with the metadata, and its other texts are of code the package bundles."""
    named = [
        r.statement.expression
        for r in stated
        if not r.is_of_file and r.statement.expression is not None
    ]
    return [
        r
        for r in stated
        if not r.is_of_file
        or r.statement.outcome != SEVERAL_TEXTS
        or not texts_hold_all(r.statement.candidates, named)
    ]
