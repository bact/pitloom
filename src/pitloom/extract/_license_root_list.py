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
from dataclasses import replace
from typing import Final

from pitloom.core.licence_list import read_list
from pitloom.core.project import ProjectMetadata
from pitloom.extract._core_metadata import CLASSIFIERS_LIST, licence_classifier_names
from pitloom.extract._license_reading import is_classifier_list
from pitloom.extract._license_relation import names_no_licence
from pitloom.extract._license_root_read import (
    DECLARED_KEY,
    RootLicence,
    RootRead,
    read_alone,
)
from pitloom.messages import emit
from pitloom.messages.licences import LICENSE_AMBIGUOUS

__all__ = ["listed_classifiers"]

log: Final = logging.getLogger(__name__)


def listed_classifiers(
    main: RootRead | None, metadata: ProjectMetadata
) -> tuple[RootRead, ...]:
    """The licences of the first list of classifiers of the project's
    *metadata*, each read alone, when they stand for its licence: they are
    *main*, its settled one, or *main* names none (``Dual License``). Empty
    otherwise. Said once per list, a ``WARNING:`` (``license-ambiguous``)."""
    if main is None or main.source is None:
        return ()
    if not names_no_licence(main.statement):
        return ()
    lists = [s for s in metadata.stated_licences if is_classifier_list(s)]
    lists.sort(key=lambda s: s.source != main.source)
    if not lists:
        return ()
    held = lists[0]
    listed = read_list(CLASSIFIERS_LIST, licence_classifier_names(held.text))
    alone = (
        read_alone(held._replace(text=(f"License :: {name}",)), beside_stated=True)
        for name in listed.statements
    )
    reads = tuple(r for r in alone if r is not None)
    if held.source == main.source and DECLARED_KEY in metadata.provenance:
        entry = metadata.provenance[DECLARED_KEY]
        reads = tuple(
            replace(r, licence=RootLicence(r.licence.value, entry)) for r in reads
        )
    emit(
        log,
        LICENSE_AMBIGUOUS,
        logging.WARNING,
        once="license-classifiers:" + "\x00".join(held.text),
        classifiers=held.text,
    )
    return reads
