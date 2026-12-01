# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which model a Model Provenance Kit report is about.

A report names its subject as the kit was given it: a Hugging Face model id
or a local folder's path, as typed (``model_info.model_path`` of a
``scan``; ``model_a`` or ``model_b`` of a ``compare``, either side). It
applies to a model when the subject is that model's Hub id, compared the
Hub's way (:func:`~pitloom.core.base_model.base_model_key`), or resolves to
the folder holding the model's file: a relative subject against the current
directory, compared after :func:`os.path.normpath` (lexically) and, only
when that differs, after :func:`os.path.realpath`. A path is used to bind,
never written to the SBOM.

See also: :mod:`pitloom.enrich.provenance_kit` (its caller).
"""

from __future__ import annotations

import dataclasses
import os
from pathlib import Path

from pitloom.core.base_model import base_model_key
from pitloom.core.current_dir import absolute_path
from pitloom.core.dataset_names import is_hub_repo_id
from pitloom.core.provenance_finding import KitFinding, KitModel, KitReport
from pitloom.enrich.provenance_kit._report import finding_provenance

__all__ = ["bind_report"]


def _same_folder(subject: str, folder: Path) -> bool:
    """Whether the path *subject* names *folder*."""
    named = os.path.normcase(os.path.normpath(absolute_path(subject)))
    held = os.path.normcase(os.path.normpath(absolute_path(folder)))
    if named == held:
        return True
    return os.path.normcase(os.path.realpath(named)) == os.path.normcase(
        os.path.realpath(held)
    )


def _names(subject: str, hub_id: str | None, folder: Path | None) -> bool:
    """Whether *subject* names the model of Hub id *hub_id* or in *folder*."""
    stated = subject.strip()
    if not stated:
        return False
    if hub_id is not None and is_hub_repo_id(stated):
        if base_model_key(stated) == base_model_key(hub_id):
            return True
    return folder is not None and _same_folder(subject, folder)


def bind_report(
    report: KitReport, hub_id: str | None, folder: Path | None
) -> KitFinding | None:
    """*report* bound to the model of Hub id *hub_id*, whose file is in
    *folder* (either ``None`` when it has none), or ``None`` when its
    subject is neither. A ``compare`` binds by either side, the first that
    names the model; its candidate's other model is then the other side."""
    for index, subject in enumerate(report.subjects):
        if not _names(subject, hub_id, folder):
            continue
        candidates = report.candidates
        if report.kind == "compare":
            other = report.subjects[1 - index]
            candidates = tuple(
                dataclasses.replace(c, other=KitModel(model_id=other))
                for c in candidates
            )
        return KitFinding(
            report=report,
            subject=subject,
            candidates=candidates,
            provenance=finding_provenance(report),
        )
    return None
