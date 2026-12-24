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
from pitloom.extract._license_reading import is_classifier_list, licence_text
from pitloom.extract._license_relation import names_no_licence
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootLicence,
    RootRead,
    read_alone,
)
from pitloom.extract._license_words import joins_licences
from pitloom.messages import emit
from pitloom.messages.licences import LICENSE_AMBIGUOUS

__all__ = ["listed_classifiers"]

log: Final = logging.getLogger(__name__)


def _list_for(
    main: RootRead,
    beside: RootRead | None,
    metadata: ProjectMetadata,
    recorded: Collection[str],
) -> StatedLicence | None:
    """The list of classifiers that stands for the licence of *metadata*:
    *main*, its settled one; else, when *main* names none (``Dual License``),
    the first list, unless a source before it names a licence, *beside*, or a
    conflict that lists either (*recorded*, its values) keeps another."""
    for stated in metadata.stated_licences:
        if is_classifier_list(stated) and stated.source == main.source:
            return stated
    before = None if beside is None else beside.source
    kept = main.licence.value.strip() in recorded
    for stated in () if kept else metadata.stated_licences:
        if before is not None and stated.source == before:
            break
        if is_classifier_list(stated):
            named = (licence_text(stated) or "").strip()
            return None if named in recorded else stated
    return None


def listed_classifiers(
    main: RootRead | None,
    beside: RootRead | None,
    metadata: ProjectMetadata,
    recorded: Collection[str],
) -> tuple[RootRead, ...]:
    """The licences of the list of classifiers that stands for the licence
    of the project's *metadata* (*main*, its settled one, and *beside*, the
    first other that names one; *recorded*, the values of a conflict between
    its sources), each read alone; empty when none does, or when *main* says
    how they all combine (``BSD or Apache License``). Said once per list,
    a ``WARNING:`` (``license-ambiguous``), but for names of one licence,
    which are that licence."""
    if main is None or main.source is None or not names_no_licence(main.statement):
        return ()
    held = _list_for(main, beside, metadata, recorded)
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
