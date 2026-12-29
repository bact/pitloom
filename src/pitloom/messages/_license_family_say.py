# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Saying that one source names only a family of licences and another a
licence of it.

See also: :mod:`pitloom.messages._license_family` (the entry).
"""

from __future__ import annotations

import logging
from typing import Any

from pitloom.messages._datasets_say import DatasetModel
from pitloom.messages._emit import emit
from pitloom.messages._license_family import (
    DATASET_FAMILY_LINE,
    LICENSE_FAMILY,
    MODEL_DATASET_FAMILY_LINE,
    PROJECT_FAMILY_LINE,
    SDIST_FAMILY_LINE,
)


def say_project_family(
    log: logging.Logger, project: str, family: str, member: str, *, sdist: bool = False
) -> None:
    """The ``INFO:`` (``license-ambiguous/family``) that a source of *project*, a
    directory or, with *sdist*, an archive, names *family* and another its
    licence *member*, which is used; once per project and pair."""
    # Any: as below.
    named: dict[str, Any] = {"archive" if sdist else "dir": project}
    emit(
        log,
        LICENSE_FAMILY,
        logging.INFO,
        line=SDIST_FAMILY_LINE if sdist else PROJECT_FAMILY_LINE,
        once=f"license-family|{project}|{family}|{member}",
        field="license",
        license=family,
        expression=member,
        **named,
    )


def say_dataset_family(
    log: logging.Logger, model: DatasetModel, dataset: str, family: str, member: str
) -> None:
    """The same of two references of *model* to *dataset*, once per model,
    dataset and pair."""
    # Any: emit() also has typed keywords, which a dict of str cannot match.
    named: dict[str, Any]
    if model.file is not None:
        line = DATASET_FAMILY_LINE
        named = {"file": model.file}
    else:
        line = MODEL_DATASET_FAMILY_LINE
        named = {"model": str(model.name)}
    emit(
        log,
        LICENSE_FAMILY,
        logging.INFO,
        line=line,
        once=f"license-family|{named}|{dataset}|{family}|{member}",
        dataset=dataset,
        dataset_field="license",
        license=family,
        expression=member,
        **named,
    )
