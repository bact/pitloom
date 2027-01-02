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
from collections.abc import Iterable, Sequence
from dataclasses import replace

from pitloom.core import claim as cm
from pitloom.core.claim.entry import ReadEntry
from pitloom.core.claim_entry import claims_entry
from pitloom.core.invocation import caller_claim
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._license import stating_file
from pitloom.extract._license_reading import is_classifier_list, licence_text
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    LICENCE_ARGUMENTS,
    RootLicence,
    RootRead,
    read_alone,
    settled_licence,
)
from pitloom.extract._license_root_values import value_of
from pitloom.extract._license_statement import StatementSource, read_statement
from pitloom.messages import emit
from pitloom.messages.metadata_no_effect import METADATA_NO_EFFECT_CALLER_LICENSE

__all__ = [
    "callers_own",
    "is_of_caller",
    "named_for_caller",
    "say_caller_unused",
    "settled_entry",
]

log = logging.getLogger(__name__)


def _is_changed(name: str, carried: StatedLicence, entry: str | None) -> bool:
    """Whether *name*, the licence of a project's metadata, is not the one
    its reader took from *carried*, the statement *entry* is of: a library
    caller set another since."""
    text = (licence_text(carried) or "").strip()
    if text == name.strip():
        return False
    if not isinstance(entry, ReadEntry) or entry.claim.method != cm.MATCHED:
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


def is_of_caller(read: RootRead, metadata: ProjectMetadata) -> bool:
    """Whether *read* is the licence a library caller set on *metadata* after the
    reader, which has a line of its own (:func:`say_caller_unused`)."""
    carried = _changed_from(metadata)
    return carried is not None and read.source == carried.source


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


def say_caller_unused(
    declared: Sequence[RootRead],
    passed: Iterable[RootRead],
    concluded: RootLicence | None,
    metadata: ProjectMetadata,
) -> None:
    """One ``WARNING:`` for a licence a library caller set on *metadata* that
    is not among those *declared*, nor the one *concluded*, as the caller kept
    its provenance: that of several classifiers, which one of them does not
    replace either, or of a licence file. A blank one is none, and one *passed*
    over has the line of that."""
    name, carried = metadata.license_name, _changed_from(metadata)
    if name is None or not name.strip() or carried is None or not declared:
        return
    if any(
        r.statement.path is None and name in (r.licence.value, r.text) for r in passed
    ):
        return
    values = list(dict.fromkeys(_declared_value(one, name) for one in declared))
    held = {*values, _reading(value_of(concluded) or "")}
    if _reading(name) in held and not is_classifier_list(carried):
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
