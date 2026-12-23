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

from pitloom.messages._emit import emit
from pitloom.messages._license_family import (
    DATASET_FAMILY_LINE,
    LICENSE_FAMILY,
    PROJECT_FAMILY_LINE,
)


def say_project_family(
    log: logging.Logger, project_dir: str, family: str, member: str
) -> None:
    """The ``INFO:`` (``license-ambiguous/family``) that a source of the project at
    *project_dir* names *family* and another its licence *member*, which is
    used; once per project and pair."""
    emit(
        log,
        LICENSE_FAMILY,
        logging.INFO,
        line=PROJECT_FAMILY_LINE,
        once=f"license-family|{project_dir}|{family}|{member}",
        dir=project_dir,
        field="license",
        license=family,
        expression=member,
    )


def say_dataset_family(
    log: logging.Logger, dataset: str, family: str, member: str
) -> None:
    """The same of two references to *dataset*."""
    emit(
        log,
        LICENSE_FAMILY,
        logging.INFO,
        line=DATASET_FAMILY_LINE,
        once=f"license-family|dataset|{dataset}|{family}|{member}",
        dataset=dataset,
        dataset_field="license",
        license=family,
        expression=member,
    )
