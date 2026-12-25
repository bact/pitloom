# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The conflict record of statements made up for a test, as
:func:`pitloom.extract._license_root_record.licence_record` makes it of a
package's.

See also: license_statement_rows.py (what LicenseID answers).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pitloom.core import claim as cm
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.extract._license_claims import conclusion_claims, statement_source
from pitloom.extract._license_conclude import (
    RELATION_UNKNOWN,
    STATEMENTS_DIFFER,
    Conclusion,
    conclude,
)
from pitloom.extract._license_root_read import RootLicence, RootRead
from pitloom.extract._license_root_record import Statements, licence_record
from pitloom.extract._license_statement import LicenseStatement

MANIFEST = cm.SourceRef(
    label="pyproject.toml", kind=cm.KIND_MANIFEST, location="project.license"
)


def root_read(
    statement: LicenseStatement,
    source: cm.SourceRef | None = None,
    *,
    tool: str | None = None,
) -> RootRead:
    """*statement* as the licence of a package's *source* (by default the
    file it is of, else the manifest), which *tool* read."""
    if source is None:
        source = MANIFEST if statement.path is None else statement_source(statement)
    value = statement.expression or statement.written or "a text"
    claim = cm.Claim(
        field=cm.LICENSE_FIELD,
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        source=source,
        value=value,
        tool=tool,
    )
    licence = RootLicence(value, claims_entry(claim))
    return RootRead(statement, licence, source.label, value, source)


def record_of(
    *statements: LicenseStatement,
    conclusion: Conclusion | None = None,
    sources: Sequence[cm.SourceRef | None] = (),
    **given: Any,
) -> cm.ConflictRecord | None:
    """The record of *statements*, of *sources* when given: each that
    declares a licence is declared, a value that names none is passed over,
    and *conclusion* (default: theirs) is concluded. *given* replaces a field
    of the :class:`~pitloom.extract._license_root_record.Statements`."""
    places = sources or [None] * len(statements)
    reads = [root_read(s, p) for s, p in zip(statements, places, strict=True)]
    found = conclude(statements) if conclusion is None else conclusion
    concluded = None
    if found.expression is not None:
        claim = conclusion_claims(statements, found).claims[-1]
        concluded = RootLicence(found.expression, claims_entry(claim))
    declared = [read for read in reads if read.declares]
    said = Statements(
        declared,
        reads,
        nameless=[read for read in reads if read.is_value],
        concluded=concluded,
        disagree=found.reason in (STATEMENTS_DIFFER, RELATION_UNKNOWN),
    )
    return licence_record(said._replace(**given))


def caller_read(value: str, words: str | None = None) -> RootRead:
    """The licence *value* a library caller gives, with its *words*."""
    read = root_read(LicenseStatement("license", "read", "id", expression=value))
    entry = claims_entry(caller_claim(cm.LICENSE_FIELD, words))
    return RootRead(read.statement, RootLicence(value, entry), "a caller", value)


def facets(record: cm.ConflictRecord | None, names: str) -> list[tuple[Any, ...]]:
    """The facets *names* of each candidate: its own, else its claim's."""
    assert record is not None
    assert not cm.conflict_problems(record)
    return [
        tuple(getattr(c if hasattr(c, n) else c.claim, n) for n in names.split())
        for c in record.candidates
    ]
