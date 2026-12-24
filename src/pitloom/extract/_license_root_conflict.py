# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Two statements of one project's metadata that differ: a ``License`` field
and a classifier, an sdist's ``PKG-INFO`` and its manifest.

See also: :mod:`pitloom.extract._license_root` (what is concluded beside
such a conflict), :mod:`pitloom.extract.project._field_agreement` (two
sources a reader compares).
"""

from __future__ import annotations

import logging

from pitloom.core.field_conflict import (
    ConflictSide,
    FieldConflict,
    source_order_conflict,
)
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license_classify import is_broken_expression, is_weak_licence
from pitloom.extract._license_reading import statement_of
from pitloom.extract._license_relation import names_no_licence, relate
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootRead,
    is_project_file,
    read_alone,
)
from pitloom.extract._license_statement import NO_MATCH, LicenseStatement
from pitloom.extract._license_words import names_another_licence
from pitloom.messages import emit
from pitloom.messages.metadata import METADATA_CONFLICT, TWO_STATEMENTS_LINE

__all__ = ["differ", "metadata_conflict", "statements_differ"]

log = logging.getLogger(__name__)


def differ(first: LicenseStatement, second: LicenseStatement) -> bool:
    """Whether two statements of one project's metadata state two licences.
    One that names no licence states none; one may say less or more of the
    variant or name the family of the other; a text that could not be read,
    or that names no one licence (several, a notice), tells nothing."""
    first_none, second_none = names_no_licence(first), names_no_licence(second)
    if first_none != second_none:
        silent, other = (first, second) if first_none else (second, first)
        return names_another_licence(silent, [other])
    for one in (first, second):
        if one.expression is None and one.outcome != NO_MATCH:
            return False
    if any(is_broken_expression(s.written or "") for s in (first, second)):
        return first.written != second.written
    return relate(first, second).conflict or first_none


def statements_differ(first: StatedLicence, second: StatedLicence) -> bool:
    """:func:`differ` for two licences as carried. The header a build wrote
    from the manifest's text or ``file`` table is that text, folded."""
    if isinstance(first.text, str) and isinstance(second.text, str):
        if first.text.split() == second.text.split():
            return False
    one = statement_of(first, beside_stated=True)
    other = statement_of(second, beside_stated=True)
    return one is not None and other is not None and differ(one, other)


def _all_differ(main: RootRead, carried: StatedLicence) -> bool:
    """Whether *carried* differs from *main*. Several classifiers do only
    when each does: that all of them apply is assumed."""
    texts = [carried.text] if isinstance(carried.text, str) else carried.text
    for text in texts:
        value: str | tuple[str, ...] = text
        if not isinstance(carried.text, str):
            value = (text,)
        one = statement_of(carried._replace(text=value), beside_stated=True)
        if one is None or is_weak_licence(one.written or ""):
            return False
        if names_no_licence(main.statement) and names_no_licence(one):
            return False
        if not differ(main.statement, one):
            return False
    return True


def metadata_conflict(
    main: RootRead, metadata: ProjectMetadata
) -> FieldConflict | None:
    """The conflict of *main*, the settled licence of the project's
    *metadata*, with the first other statement there that differs, with one
    ``WARNING:`` (``metadata-conflict``); ``None`` when there is none. For a
    licence of a reader only: a library caller's has no source."""
    if main.source is None:
        return None
    for carried in metadata.stated_licences:
        if carried.source == main.source or is_project_file(carried):
            continue
        if not _all_differ(main, carried):
            continue
        other = read_alone(carried, beside_stated=True)
        if other is None:
            continue
        emit(
            log,
            METADATA_CONFLICT,
            logging.WARNING,
            line=TWO_STATEMENTS_LINE,
            once=f"two-licences|{main.shown}|{main.text}|{other.text}",
            file=main.shown,
            field=DECLARED_KEY,
            kept=main.licence.value,
            dropped=other.licence.value,
        )
        kept, dropped = (ConflictSide(*r.licence) for r in (main, other))
        return source_order_conflict(DECLARED_KEY, kept, dropped)
    return None
