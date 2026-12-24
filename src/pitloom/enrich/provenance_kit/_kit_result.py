# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What one run of the Model Provenance Kit gave, or why it was not made.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (the runs).
"""

from __future__ import annotations

from dataclasses import dataclass

from pitloom.core.claim.outcome_names import REASON_TOOL_NOT_APPLICABLE
from pitloom.core.kit_report import KitReport

__all__ = ["RunResult"]


@dataclass(frozen=True)
class RunResult:
    """What one run of the kit gave.

    Attributes:
        kind: The subcommand run (:data:`~._runner.SUBCOMMANDS`).
        base: For ``compare``, the base model's Hub id it was run against.
        report: The report read; ``None`` when the run gave none.
        failure: Why it gave none, in fixed words (``FAILED_*``).
        not_run: Why the run was not started, in fixed words
            (:data:`~._runner.NOT_RUN_NOT_CACHED`, a ``NOTE_*`` of
            :mod:`._kit_compared` or
            :func:`._kit_folder.cause_note`); ``None`` for a run started.
        reason: The source outcome's reason for a run not started.
        unattributed: Why the report read cannot be tied to the file the
            run is of, in fixed words (:func:`._kit_loaded.unattributed`;
            its report is then not kept); ``None`` when it can, or needs
            no check.
    """

    kind: str
    base: str | None = None
    report: KitReport | None = None
    failure: str | None = None
    not_run: str | None = None
    reason: str = REASON_TOOL_NOT_APPLICABLE
    unattributed: str | None = None
