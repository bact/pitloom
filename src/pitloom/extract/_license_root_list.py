# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Several ``License ::`` classifiers of a package's metadata: each is a
licence of its own, and nothing is concluded beside them, as the format does
not say how they combine (:mod:`pitloom.core.licence_list`).

See also: :mod:`pitloom.extract._license_root` (the caller).
"""

from __future__ import annotations

import logging
from collections.abc import Collection
from dataclasses import replace
from typing import Final

from pitloom.core.licence_list import read_list
from pitloom.core.project import ProjectMetadata
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract._core_metadata import CLASSIFIERS_LIST, licence_classifier_names
from pitloom.extract._license_compare import unnamed_of, widest_list
from pitloom.extract._license_reading import is_classifier_list, licence_text
from pitloom.extract._license_relation import names_no_licence
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootLicence,
    RootRead,
    read_alone,
    subject_of,
)
from pitloom.extract._license_words import joins_licences
from pitloom.messages import emit
from pitloom.messages.licences import LICENSE_AMBIGUOUS
from pitloom.messages.metadata import (
    CLASSIFIERS_NOT_HELD_LINE,
    METADATA_NO_EFFECT_CLASSIFIERS,
    PACKAGE_CLASSIFIERS_NOT_HELD_LINE,
)

__all__ = ["listed_classifiers", "say_unnamed"]

log: Final = logging.getLogger(__name__)


def _list_for(
    main: RootRead,
    beside: RootRead | None,
    metadata: ProjectMetadata,
    kept: str | None,
) -> StatedLicence | None:
    """The list of classifiers that stands for the licence of *metadata*:
    the one its conflict *kept*; with no conflict, the one that names most,
    unless a licence field speaks, *main*, its settled one, or *beside*."""
    lists = [one for one in metadata.stated_licences if is_classifier_list(one)]
    if kept is not None:
        named = ((one, (licence_text(one) or "").strip()) for one in lists)
        return next((one for one, name in named if name == kept), None)
    fields = [one for one in (main, beside) if one is not None and not one.classified]
    if any(not names_no_licence(one.statement) for one in fields):
        return None
    return widest_list(lists)


def is_several(read: RootRead) -> bool:
    """Whether *read* is a list of classifiers that names several licences."""
    return read.classified and read.statement.written is None


def say_unnamed(
    settled: RootRead | None, metadata: ProjectMetadata, recorded: Collection[str]
) -> None:
    """One ``INFO:`` (``metadata-no-effect/classifiers``) for each list of
    classifiers of *metadata* that names licences *settled*, the licence a
    field states, does not hold; not for a list of a conflict (*recorded*),
    whose ``WARNING:`` names it, nor for the same names twice."""
    if settled is None or settled.source is None or settled.classified:
        return
    if names_no_licence(settled.statement):
        return
    said: set[str] = set()
    for carried in metadata.stated_licences:
        if not is_classifier_list(carried) or licence_text(carried) in recorded:
            continue
        names = [n for n in unnamed_of(carried, settled.statement) if n not in said]
        read = read_alone(carried, beside_stated=True)
        if not names or read is None:
            continue
        said.update(names)
        licences, licence = ", ".join(names), settled.licence.value
        emit(
            log,
            METADATA_NO_EFFECT_CLASSIFIERS,
            logging.INFO,
            line=CLASSIFIERS_NOT_HELD_LINE
            if read.package is None
            else PACKAGE_CLASSIFIERS_NOT_HELD_LINE,
            once=f"classifiers-not-held|{metadata.name}|{read.shown}|{licences}"
            f"|{licence}",
            **subject_of(read),
            field=DECLARED_KEY,
            licences=licences,
            expression=licence,
        )


def listed_classifiers(
    main: RootRead | None,
    beside: RootRead | None,
    metadata: ProjectMetadata,
    kept: str | None,
) -> tuple[RootRead, ...]:
    """The licences of the list of classifiers that stands for the licence
    of the project's *metadata* (*main*, its settled one, and *beside*, the
    first other that names one; *kept*, the value the conflict between its
    sources keeps, ``None`` with no conflict), each read alone; empty when
    none does, or when *main* says how they all combine (``BSD or Apache
    License``). Said once per list, a ``WARNING:`` (``license-ambiguous``),
    but for names of one licence, which are that licence."""
    if main is None or main.source is None:
        return ()
    held = _list_for(main, beside, metadata, kept)
    if held is None:
        return ()
    listed = read_list(CLASSIFIERS_LIST, licence_classifier_names(held.text))
    alone = (
        read_alone(held._replace(text=(f"License :: {name}",)), beside_stated=True)
        for name in listed.statements
    )
    reads = tuple(r for r in alone if r is not None)
    if joins_licences(main.statement, [r.statement for r in reads]):
        return ()
    if held.source == main.source and DECLARED_KEY in metadata.provenance:
        entry = metadata.provenance[DECLARED_KEY]
        reads = tuple(
            replace(r, licence=RootLicence(r.licence.value, entry)) for r in reads
        )
    one = {r.statement.expression for r in reads}
    if len(one) == 1 and None not in one:
        return reads[:1]
    emit(
        log,
        LICENSE_AMBIGUOUS,
        logging.WARNING,
        once="license-classifiers:" + "\x00".join(held.text),
        classifiers=held.text,
    )
    return reads
