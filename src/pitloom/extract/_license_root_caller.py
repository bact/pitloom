# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence that a library caller set on a project's metadata after a
reader had filled it, whose provenance may still be of what the reader read.

See also: :mod:`pitloom.extract._license_root` (the licences declared) and
:mod:`pitloom.extract._license_root_statements` (the conflict record).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import replace

from pitloom.core import claim as cm
from pitloom.core.claim.entry import LegacyEntry
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license import stating_file
from pitloom.extract._license_reading import is_classifier_list, licence_text
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    LICENCE_ARGUMENTS,
    RootLicence,
    RootRead,
    is_project_file,
    read_alone,
    settled_licence,
)
from pitloom.extract._license_root_values import value_of
from pitloom.extract._license_statement import StatementSource, read_statement
from pitloom.extract._license_words import value_states_a_licence
from pitloom.messages import emit
from pitloom.messages.metadata_no_effect import METADATA_NO_EFFECT_CALLER_LICENSE

__all__ = ["callers_own", "named_for_caller", "say_caller_unused", "settled_entry"]

log = logging.getLogger(__name__)


def _is_changed(name: str, carried: StatedLicence, entry: str | None) -> bool:
    """Whether *name*, the licence of a project's metadata, is not the one
    its reader took from *carried*, the statement *entry* is of: a library
    caller set another since."""
    text = (licence_text(carried) or "").strip()
    if text == name.strip():
        return False
    if not isinstance(entry, LegacyEntry) or entry.claim.method != cm.MATCHED:
        return True
    read = read_statement(text, StatementSource("license"))
    told = () if read is None else (read.expression, *read.candidates)
    return name not in told


def _changed_from(metadata: ProjectMetadata) -> StatedLicence | None:
    """The statement that the licence of *metadata* was from before a library
    caller set another and kept its provenance; ``None`` when none did."""
    name, carried = metadata.license_name, settled_licence(metadata)
    entry = metadata.provenance.get(DECLARED_KEY)
    if name is None or carried is None or not _is_changed(name, carried, entry):
        return None
    return carried


def settled_entry(metadata: ProjectMetadata) -> str | None:
    """The provenance entry of the settled licence of *metadata*: a library
    caller's when one set it after the reader (:func:`_is_changed`), whose
    entry is of another value. An entry the caller gave names no statement
    carried, so it is as it is."""
    if _changed_from(metadata) is None:
        return metadata.provenance.get(DECLARED_KEY)
    argument = LICENCE_ARGUMENTS[DECLARED_KEY]
    return claims_entry(caller_claim(DECLARED_KEY, argument=argument))


def callers_own(reads: Sequence[RootRead], metadata: ProjectMetadata) -> list[RootRead]:
    """*reads*, the settled licence of *metadata* as the library caller's when
    one set it after the reader (:func:`_is_changed`): no source states it."""
    name, carried = metadata.license_name, _changed_from(metadata)
    if name is None or carried is None:
        return list(reads)
    own = settled_entry(metadata) or ""
    return [
        replace(
            one,
            licence=RootLicence(one.licence.value, own),
            shown=stating_file(own),
            text=name,
            source=None,
        )
        if one.source == carried.source and name in (one.licence.value, one.text)
        else one
        for one in reads
    ]


def named_for_caller(
    main: RootRead | None, metadata: ProjectMetadata
) -> RootRead | None:
    """*main*, the settled licence of *metadata*, which a message names by the
    calling script when a library caller set it after the reader."""
    if main is None or _changed_from(metadata) is None:
        return main
    return replace(main, shown=stating_file(settled_entry(metadata)))


def _reading(value: str) -> str:
    """*value*, a licence as a caller sets it, as the SBOM has it: the
    expression it is read as, else as it is written."""
    read = read_statement(value, StatementSource(DECLARED_KEY))
    return value if read is None or read.expression is None else read.expression


def _declared_value(one: RootRead, name: str) -> str:
    """The licence declared by *one*: *name*, the caller's, where it took the
    place of the text that *one* was read from (a ``license.file`` table)."""
    if one.licence.value == name:
        return _reading(name)
    return one.statement.expression or one.licence.value


def _is_unused(name: str, carried: StatedLicence, values: Sequence[str | None]) -> bool:
    """Whether *name*, set in place of *carried*, is not used, the licences
    declared and concluded being *values*. One set over several classifiers
    replaces none of them, even when it is one of them. One that names no
    licence (``Dual``) has the line of a value passed over, but not where a
    licence file gave the licence."""
    if is_classifier_list(carried):
        return True
    if _reading(name) in values:
        return False
    return is_project_file(carried) or value_states_a_licence(name)


def say_caller_unused(
    declared: Sequence[RootRead],
    concluded: RootLicence | None,
    metadata: ProjectMetadata,
) -> None:
    """One ``WARNING:`` for a licence a library caller set on *metadata* that
    is not among those *declared*, nor the one *concluded*, as the caller kept
    its provenance: that of several classifiers, or of a licence file. A blank
    one is none."""
    name, carried = metadata.license_name, _changed_from(metadata)
    if name is None or not name.strip() or carried is None or not declared:
        return
    values = list(dict.fromkeys(_declared_value(one, name) for one in declared))
    if not _is_unused(name, carried, [*values, value_of(concluded)]):
        return
    kept = read_alone(carried, beside_stated=True)
    file, used = stating_file(settled_entry(metadata)), ", ".join(values)
    emit(
        log,
        METADATA_NO_EFFECT_CALLER_LICENSE,
        logging.WARNING,
        once=f"caller-licence|{metadata.name}|{file}|{name}|{used}",
        file=file,
        field=DECLARED_KEY,
        license=name,
        source=carried.source.label if kept is None else kept.shown,
        expression=used,
    )
