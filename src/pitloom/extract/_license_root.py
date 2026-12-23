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
from collections.abc import Iterable, Sequence
from dataclasses import replace
from typing import Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license import stating_file
from pitloom.extract._license_claims import statement_claims
from pitloom.extract._license_claims_conflict import conclusion_claims
from pitloom.extract._license_classify import classify_license
from pitloom.extract._license_conclude import (
    ONLY,
    RELATION_UNKNOWN,
    STATEMENTS_DIFFER,
    Conclusion,
    conclude,
    with_variant,
)
from pitloom.extract._license_detect import member_file
from pitloom.extract._license_entries import (
    DETECTION_METHOD,
    LicenceOrigin,
    matched_licence_entry,
    stated_licence_entry,
)
from pitloom.extract._license_reading import statement_of
from pitloom.extract._license_relation import (
    RIGHT,
    VARIANT,
    holds_licence,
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

    @property
    def declares(self) -> bool:
        """Whether it declares a licence or names a family of licences."""
        found = self.statement
        return found.expression is not None or statement_family(found) is not None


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


def _file_read(licence: StatedLicence, *, beside_stated: bool) -> _Read | None:
    """What the project file of *licence* says; ``None`` when nothing."""
    statement = statement_of(licence, beside_stated=beside_stated)
    if statement is None or not isinstance(licence.text, str):
        return None
    origin = LicenceOrigin(licence.source)
    shown = member_file(licence.source.label, licence.source.container)
    if statement.expression is None or statement.written is not None:
        stated = RootLicence(licence.text, stated_licence_entry(origin))
        return _Read(statement, stated, shown, licence.text)
    matched = RootLicence(statement.expression, matched_licence_entry(origin))
    return _Read(statement, matched, shown, licence.text)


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
    return _Read(statement, RootLicence(value, entry), stating_file(entry), text)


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
    a variant that is stated is never guessed. Several classifiers are not
    read for it."""
    expression = main.statement.expression
    source = _claim_source(metadata.provenance.get(DECLARED_KEY))
    if source is None or expression is None:
        return None
    if with_variant(expression, ONLY) == expression:
        return None
    for carried in metadata.stated_licences:
        several = not isinstance(carried.text, str) and len(carried.text) > 1
        if carried.source == source or several or _is_project_file(carried):
            continue
        other = statement_of(carried, beside_stated=True)
        if other is not None and other.expression is not None:
            found = relate(main.statement, other)
            if found.levels == (VARIANT,) and found.specific == RIGHT:
                return other
    return None


def _passed_over(read: _Read, *, concluded: bool) -> bool:
    """Whether *read* declares no licence and is left out beside one that
    does: a value that names none (``Proprietary``; ruled
    2026-12-08), or a text that only names some once one is *concluded*. A
    text of several licences, or one not read, is not: nothing told what
    it says."""
    if read.declares:
        return False
    outcome = read.statement.outcome
    return outcome == NO_MATCH or (concluded and outcome in _NAMING)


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


def _disagree(declared: Sequence[_Read], caller: RootLicence | None) -> bool:
    """Whether the licences *declared*, and the one the *caller* concludes,
    differ or cannot be compared. A text that declares none is no side."""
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


def _statements_of(
    metadata: ProjectMetadata, main: _Read | None
) -> tuple[list[_Read], list[_Read]]:
    """*main*, the metadata's statement, and each project file's; and the
    files' alone. A file whose text *main* holds is one statement with it."""
    # an id both state is two statements; a whole text both hold is one
    is_text = main is not None and main.statement.written is None
    words = _same_words(main.text) if main is not None and is_text else None
    read = (
        _file_read(carried, beside_stated=main is not None)
        for carried in metadata.stated_licences
        if _is_project_file(carried)
    )
    files = [r for r in read if r is not None and _same_words(r.text) != words]
    return (files if main is None else [main, *files]), files


def read_root_licences(metadata: ProjectMetadata) -> RootLicences:
    """The licences of the main package of *metadata*
    (:class:`RootLicences`), each statement read alone. A file whose text
    is the metadata's own (a ``file`` table, a ``License`` header) is one
    statement with it.

    Says one ``INFO:`` for each stated value passed over
    (``metadata-no-effect/no-license-named``) and for each file of several
    licences or of a notice nothing agrees with (``license-ambiguous``)."""
    main = _metadata_read(metadata)
    stated, files = _statements_of(metadata, main)
    variant = None if main is None else _variant_beside(main, metadata)
    statements = [r.statement for r in stated] + ([variant] if variant else [])
    caller = _caller_concluded(metadata)
    concluded = _concluded_licence(statements, conclude(statements))

    named = next((e for r in stated if (e := r.statement.expression)), None)
    passed = [
        r for r in stated if named and _passed_over(r, concluded=concluded is not None)
    ]
    _say_passed_over(passed, named or "")
    _say_files(files, None if concluded is None else concluded.value)
    kept = [r for r in stated if r.declares or r is main]
    if not kept and metadata.license_name:
        # A file's own value that names no licence, with nothing beside it.
        name, entry = metadata.license_name, metadata.provenance.get(DECLARED_KEY)
        only = (RootLicence(name, entry),) if entry and name.strip() else ()
        return RootLicences(only, caller)
    declared = [r for r in kept if r not in passed]
    return RootLicences(
        tuple(r.licence for r in declared),
        caller or concluded,
        _disagree(declared, caller),
    )
