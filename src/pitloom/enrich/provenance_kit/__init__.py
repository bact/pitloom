# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Model Provenance Kit reports: Cisco's ``provenancekit compare|scan
--json`` output, read from a file the user names (``--provenance-report``,
the ``provenance_report`` argument, ``[tool.pitloom] provenance-report``)
and applied to the models it is about.

The kit is third-party and optional: Pitloom does not depend on it.
:func:`load_reports` reads every report of a run once, before any model is
read; :class:`ProvenanceKitEnricher` applies them. Only behind the explicit
opt-in ``--provenance-scan`` (the ``provenance_scan`` argument; no
``[tool.pitloom]`` key) does Pitloom run the kit itself, as a bounded
subprocess (:class:`KitRunner`), and read its output as a report.

See also: :mod:`pitloom.core.provenance_finding` (the record),
:mod:`pitloom.enrich.provenance_kit._report` (the reader),
:mod:`pitloom.enrich.provenance_kit._binding` (which model a report is
about), :mod:`pitloom.enrich.provenance_kit._enricher` and
:mod:`pitloom.enrich.provenance_kit._runner` (running the kit).
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

from pitloom.core.given_path import GivenPath, given_spelling
from pitloom.core.provenance_finding import KitReport
from pitloom.enrich.provenance_kit._enricher import (
    FINDING_FIELD_PREFIX,
    ProvenanceKitEnricher,
)
from pitloom.enrich.provenance_kit._report import (
    PROVENANCE_REPORT_CAP,
    REPORT_USE,
    load_report,
    read_report,
)
from pitloom.enrich.provenance_kit._runner import KitRunner

__all__ = [
    "FINDING_FIELD_PREFIX",
    "KitRunner",
    "PROVENANCE_REPORT_CAP",
    "REPORT_USE",
    "ProvenanceKitEnricher",
    "load_report",
    "load_reports",
    "read_report",
]


def load_reports(
    paths: Iterable[str | os.PathLike[str]], base_dir: Path | None = None
) -> list[KitReport]:
    """The reports in the files *paths*, each read once (one over its cap
    left out, with its ``WARNING:``): a relative one against *base_dir* (a
    project directory), else the current directory, named as given.

    Raises:
        pitloom.messages.CodedFileNotFoundError: A file is not there.
        pitloom.messages.CodedValueError: A file cannot be read, or is no
            kit report (:func:`~pitloom.enrich.provenance_kit.read_report`).
    """
    reports: list[KitReport] = []
    for path in paths:
        given = os.fspath(given_spelling(path))
        resolved: str | os.PathLike[str] = path
        if base_dir is not None and not Path(path).is_absolute():
            resolved = GivenPath(base_dir / Path(path), given)
        report = load_report(resolved)
        if report is not None:
            reports.append(report)
    return reports
