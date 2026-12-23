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
holds of it), :mod:`pitloom.extract._license` (the readers' side) and
:mod:`pitloom.core.stated_licence` (what the readers carry).
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import replace
from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.field_conflict import conflict_candidates
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license import stating_file
from pitloom.extract._license_claims import statement_claims
from pitloom.extract._license_claims_conflict import conclusion_claims
from pitloom.extract._license_classify import (
    classify_license,
    is_broken_expression,
    is_weak_licence,
)
from pitloom.extract._license_conclude import (
    ONLY,
    RELATION_UNKNOWN,
    STATEMENTS_DIFFER,
    Conclusion,
    conclude,
    with_variant,
)
from pitloom.extract._license_detect import _looks_like_spdx_license_id, member_file
from pitloom.extract._license_entries import (
    DETECTION_METHOD,
    LicenceOrigin,
    matched_licence_entry,
    stated_licence_entry,
)
from pitloom.extract._license_reading import licence_text, statement_of
from pitloom.extract._license_relation import (
    RIGHT,
    VARIANT,
    holds_licence,
    names_no_licence,
    relate,
    statement_family,
)
from pitloom.extract._license_statement import (
    NEAR_MISS,
    NO_MATCH,
    NOTICE,
    SEVERAL_TEXTS,
    TIE,
    LicenseStatement,
    StatementSource,
    read_statement,
)
from pitloom.extract._licenseid_tool import with_tool
from pitloom.extract.license_refs import classifier_terms
from pitloom.messages import emit
from pitloom.messages.licences import (
    say_license_notice,
    say_license_several_texts,
)
from pitloom.messages.metadata import METADATA_NO_EFFECT_NO_LICENSE_NAMED

log = logging.getLogger(__name__)

__all__ = ["CONCLUDED_KEY", "DECLARED_KEY", "RootLicence", "RootLicences"]
__all__ += ["read_root_licences"]

#: The provenance keys of the main package's two licences.
DECLARED_KEY: Final = "license"
CONCLUDED_KEY: Final = "license_concluded"

#: The outcomes of a text that names licences and declares none: once a
#: licence is concluded beside it, the text itself is no licence.
_NAMING: Final = frozenset({NOTICE, TIE, NEAR_MISS})


class RootLicence(NamedTuple):
    """One licence of the main package: its *value*, as the element builder
    takes it, and the provenance *entry* of its source."""

    value: str
    entry: str


class RootLicences(NamedTuple):
    """The licences of the main package: each one *declared*, the metadata's
    first, then the files' in their order; the one *concluded*, or ``None``;
    *conflict*, whether they are several and disagree."""

    declared: tuple[RootLicence, ...] = ()
    concluded: RootLicence | None = None
    conflict: bool = False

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


class _Read(NamedTuple):
    """One statement read alone, and the licence it declares when it
    declares one."""

    statement: LicenseStatement
    licence: RootLicence
    #: What a message names as its source.
    shown: str
    #: The text as carried, for :func:`_same_words`.
    text: str
    source: cm.SourceRef | None = None

    @property
    def declares(self) -> bool:
        """Whether it declares a licence or names a family of licences."""
        found = self.statement
        return found.expression is not None or statement_family(found) is not None

    @property
    def is_broken(self) -> bool:
        """Whether it is an expression LicenseID cannot read (``MIT OR
        Foo``): what it declares is not known, so it is no conclusion's."""
        written = self.statement.written or ""
        return self.statement.expression is None and is_broken_expression(written)

    @property
    def is_value(self) -> bool:
        """Whether it is a value that names no licence (``Proprietary``),
        not a file's text: a field's, or a file of one such line."""
        written = self.statement.written or ""
        if self.declares or is_weak_licence(written):
            return False
        if self.statement.path is None:
            return bool(written)
        return _looks_like_spdx_license_id(written) or self.is_broken


def _same_words(text: str) -> str:
    """*text* without what a header fold or a line end changes: the text of
    a licence file as a manifest's ``file`` table or a ``License`` header
    holds it is the file's own, one source and not two."""
    return " ".join(text.replace("\ufeff", "").split())


def _is_project_file(licence: StatedLicence) -> bool:
    """Whether *licence* is what one of the project's own files says
    (:func:`~pitloom.extract._license_detect.candidate_licence`), not its
    metadata."""
    return licence.source.kind == cm.KIND_PACKAGE_FILE


def _read_alone(licence: StatedLicence, *, beside_stated: bool) -> _Read | None:
    """What *licence*, one source's, says; ``None`` when nothing."""
    statement = statement_of(licence, beside_stated=beside_stated)
    text = licence_text(licence)
    if statement is None or text is None:
        return None
    source = licence.source
    origin = LicenceOrigin(source)
    if statement.expression is None or statement.written is not None:
        read = RootLicence(text.strip(), stated_licence_entry(origin))
    else:
        read = RootLicence(statement.expression, matched_licence_entry(origin))
    if _is_project_file(licence):
        shown = member_file(source.label, source.container)
    else:
        shown = stating_file(read.entry)
    return _Read(statement, read, shown, text, source)


def _claim_source(entry: str | None) -> cm.SourceRef | None:
    """The source of the claim *entry* keeps, if it keeps one."""
    return entry.claim.source if isinstance(entry, LegacyEntry) else None


def _metadata_read(metadata: ProjectMetadata) -> _Read | None:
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
    carried = next((s for s in metadata.stated_licences if s.source == source), None)
    if carried is not None and _is_project_file(carried):
        return None
    text = name
    if carried is not None and isinstance(carried.text, str):
        text = carried.text
        if isinstance(entry, LegacyEntry) and entry.claim.method == cm.MATCHED:
            statement = read_statement(text, place) or statement
    value = name
    # a licence text carried as written: its licence, as a file's
    matched = statement.written is None and statement.expression and text == name
    if matched:
        value = str(statement.expression)
    if entry is None:
        entry = _caller_entry(statement)
    elif matched:
        entry = with_tool(f"{entry} | Method: {DETECTION_METHOD}")
    shown = stating_file(entry)
    return _Read(statement, RootLicence(value, entry), shown, text, source)


def _other_metadata(main: _Read, metadata: ProjectMetadata) -> Iterator[_Read]:
    """The other statements of the project's metadata, each read alone, in
    the order of the sources. Several classifiers are not one: that all of
    them apply is assumed."""
    for carried in metadata.stated_licences:
        several = not isinstance(carried.text, str) and len(carried.text) > 1
        if carried.source == main.source or several or _is_project_file(carried):
            continue
        read = _read_alone(carried, beside_stated=True)
        if read is not None:
            yield read


def _declaring_beside(main: _Read | None, metadata: ProjectMetadata) -> _Read | None:
    """The first other statement of the project's metadata that declares a
    licence, when *main*, its settled one, names none (``see LICENSE``
    beside the ``MIT License`` classifier)."""
    if main is None or main.source is None or not names_no_licence(main.statement):
        return None
    return next((r for r in _other_metadata(main, metadata) if r.declares), None)


def _caller_entry(statement: LicenseStatement) -> str:
    """The entry of *statement*, a licence a library caller gave with no
    provenance: the caller's claim, with how the value was read."""
    claim = caller_claim(DECLARED_KEY)
    for read in statement_claims(statement).claims:
        claim = replace(
            claim,
            method=read.method,
            technique=read.technique,
            tool=read.tool,
            change=read.change,
        )
    return claims_entry(claim)


def _variant_beside(main: _Read, metadata: ProjectMetadata) -> LicenseStatement | None:
    """The first other statement of the project's metadata that only adds the
    variant *main*, its settled licence, leaves open (the ``GPLv3+``
    classifier beside ``GPL-3.0``, the manifest of an sdist beside its
    ``PKG-INFO``): they are one statement, so it is not declared apart, but
    a variant that is stated is never guessed."""
    expression = main.statement.expression
    if main.source is None or expression is None:
        return None
    if with_variant(expression, ONLY) == expression:
        return None
    for other in _other_metadata(main, metadata):
        if other.statement.expression is not None:
            found = relate(main.statement, other.statement)
            if found.levels == (VARIANT,) and found.specific == RIGHT:
                return other.statement
    return None


def _passed_over(read: _Read, *, concluded: bool) -> bool:
    """Whether *read* declares no licence and is left out beside one that
    does: a value that names none (``Proprietary``; ruled
    2026-12-08), or a text that only names some once one is *concluded*. A
    text of several licences, one not read and a broken expression are not:
    nothing told what they say."""
    if read.declares or read.is_broken:
        return False
    outcome = read.statement.outcome
    return outcome == NO_MATCH or read.is_value or (concluded and outcome in _NAMING)


def _say_files(files: Iterable[_Read], concluded: str | None) -> None:
    """One ``INFO:`` for each of *files* that holds several licences, or
    only a notice of one that *concluded* does not hold, once per file and
    text per process."""
    for read in files:
        found = read.statement
        digest = hashlib.sha256(read.text.encode("utf-8", "replace")).hexdigest()
        once = f"licence reading {read.shown}\x00{digest}"
        if found.outcome == SEVERAL_TEXTS:
            say_license_several_texts(
                log, once=once, file=read.shown, licences=", ".join(found.candidates)
            )
        elif found.outcome == NOTICE and found.expression is None:
            named = found.candidates[0]
            if concluded is None or not holds_licence(concluded, named):
                say_license_notice(log, once=once, file=read.shown, expression=named)


def _concluded_licence(
    statements: Sequence[LicenseStatement], conclusion: Conclusion
) -> RootLicence | None:
    """The licence of *conclusion*, with the entry of its claim; ``None``
    when nothing is concluded, or when it joins classifiers of which one
    names no SPDX licence."""
    if conclusion.expression is None or classifier_terms(conclusion.expression):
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


def _recorded(metadata: ProjectMetadata) -> set[str]:
    """The licences a conflict between two sources of the project's
    metadata already lists."""
    conflicts = metadata.field_conflicts.get(DECLARED_KEY, ())
    return {str(c["value"]) for c in conflict_candidates(conflicts)}


def _disagree(declared: Sequence[_Read], caller: RootLicence | None) -> bool:
    """Whether the licences *declared*, and the one the *caller* concludes,
    differ or cannot be compared. A text that declares none is no side, but
    for a broken expression and for one of several values naming none."""
    if len(declared) > 1 and any(r.is_broken or r.is_value for r in declared):
        return True
    sides = [read.statement for read in declared if read.declares]
    if caller is not None:
        given = read_statement(caller.value, StatementSource(CONCLUDED_KEY))
        sides += [given] if given is not None else []
    return conclude(sides).reason in (STATEMENTS_DIFFER, RELATION_UNKNOWN)


def _say_passed_over(passed: Iterable[_Read], instead: str) -> None:
    """One ``INFO:`` for each value *passed* over for the licence *instead*."""
    for read in passed:
        emit(
            log,
            METADATA_NO_EFFECT_NO_LICENSE_NAMED,
            logging.INFO,
            once=f"licence-passed-over|{read.shown}|{read.licence.value}",
            file=read.shown,
            field=DECLARED_KEY,
            license=read.licence.value,
            expression=instead,
        )


def _files_of(
    metadata: ProjectMetadata, main: _Read | None
) -> tuple[list[_Read], list[_Read]]:
    """What each project file says; and those apart from *main*, the
    metadata's statement: a file whose text *main* holds is one with it."""
    # an id both state is two statements; a whole text both hold is one
    is_text = main is not None and main.statement.written is None
    words = _same_words(main.text) if main is not None and is_text else None
    read = (
        _read_alone(carried, beside_stated=main is not None)
        for carried in metadata.stated_licences
        if _is_project_file(carried)
    )
    files = [r for r in read if r is not None]
    return files, [r for r in files if _same_words(r.text) != words]


def _conclude_from(
    stated: Sequence[_Read], settled: _Read | None, metadata: ProjectMetadata
) -> RootLicence | None:
    """The licence Pitloom concludes from *stated*; *settled*, the one of
    the metadata's sources among them."""
    if _recorded(metadata) or any(r.is_broken for r in stated):
        return None
    statements = [r.statement for r in stated]
    variant = None if settled is None else _variant_beside(settled, metadata)
    if variant is not None:
        statements.append(variant)
    return _concluded_licence(statements, conclude(statements))


def _declared_of(
    stated: Sequence[_Read], main: _Read | None, *, concluded: bool
) -> list[_Read]:
    """Those of *stated* that are declared, the values passed over left out
    and said."""
    named = next(
        (r.statement.expression or r.licence.value for r in stated if r.declares), None
    )
    kept = [r for r in stated if r.declares or r is main or r.is_value]
    if named is None:
        return kept
    passed = [r for r in stated if _passed_over(r, concluded=concluded)]
    _say_passed_over(passed, named)
    return [r for r in kept if r not in passed]


def read_root_licences(metadata: ProjectMetadata) -> RootLicences:
    """The licences of the main package of *metadata*
    (:class:`RootLicences`), each statement read alone. A file whose text
    is the metadata's own (a ``file`` table, a ``License`` header) is one
    statement with it. Nothing is concluded beside an expression that is
    broken, nor when two sources of the metadata state different licences:
    that conflict is recorded, and only the settled one is declared.

    Says one ``INFO:`` for each stated value passed over
    (``metadata-no-effect/no-license-named``) and for each file of several
    licences or of a notice nothing agrees with (``license-ambiguous``)."""
    main = _metadata_read(metadata)
    files, apart = _files_of(metadata, main)
    recorded = _recorded(metadata)
    beside = None if recorded else _declaring_beside(main, metadata)
    stated = [r for r in (main, beside, *apart) if r is not None]
    concluded = _conclude_from(stated, beside or main, metadata)
    declared = _declared_of(stated, main, concluded=concluded is not None)
    _say_files(files, None if concluded is None else concluded.value)
    caller = _caller_concluded(metadata)
    if not declared and metadata.license_name:
        # A file's own text or placeholder, with nothing beside it.
        name, entry = metadata.license_name, metadata.provenance.get(DECLARED_KEY)
        only = (RootLicence(name, entry),) if entry and name.strip() else ()
        return RootLicences(only, caller)
    values = {r.licence.value for r in declared}
    return RootLicences(
        tuple(r.licence for r in declared),
        caller or concluded,
        not (recorded and values <= recorded) and _disagree(declared, caller),
    )
