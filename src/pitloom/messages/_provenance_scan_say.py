# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Saying the lines of a Model Provenance Kit run
(:mod:`pitloom.messages._provenance_scan`).

See also: :mod:`pitloom.enrich.provenance_kit._runner` (their one caller).
"""

from __future__ import annotations

import logging

from pitloom.core.internal_error import InternalError
from pitloom.messages._emit import CodedValueError, code_of, emit, relay_extra
from pitloom.messages._field_writers import whole_seconds
from pitloom.messages._provenance_scan import (
    KIT_COMMAND,
    KIT_COMMAND_REFUSED_LINE,
    KIT_PATH_REFUSED_LINE,
    NOT_COMPARED_LINE,
    NOT_SCANNED_LINE,
    PROVENANCE_KIT_COMMAND_UNUSABLE,
    PROVENANCE_KIT_MISSING,
    PROVENANCE_SCAN_NO_EFFECT,
    PROVENANCE_SCAN_UNUSABLE,
    SCAN_EMPTY_LINE,
    SCAN_EXIT_LINE,
    SCAN_START_LINE,
    SCAN_TIMEOUT_LINE,
)
from pitloom.messages._summary import say_summary

__all__ = [
    "kit_command_refused",
    "say_kit_command",
    "warn_kit_on_path_refused",
    "warn_kit_missing",
    "warn_not_compared",
    "warn_not_scanned",
    "warn_report_refused",
    "warn_scan_empty",
    "warn_scan_exit",
    "warn_scan_start",
    "warn_scan_timeout",
]


def warn_kit_missing(log: logging.Logger) -> None:
    """The ``WARNING:`` that no ``provenancekit`` is on ``PATH``."""
    emit(log, PROVENANCE_KIT_MISSING, logging.WARNING)


def kit_command_refused(file: str, why: str) -> CodedValueError:
    """The error to raise for the ``--provenance-kit-command`` *file* not
    run, *why*."""
    return CodedValueError(
        PROVENANCE_KIT_COMMAND_UNUSABLE,
        line=KIT_COMMAND_REFUSED_LINE,
        file=file,
        why=why,
    )


def warn_kit_on_path_refused(log: logging.Logger, file: str, why: str) -> None:
    """The ``WARNING:`` that the ``provenancekit`` *file* ``PATH`` names is
    not run, *why*."""
    emit(
        log,
        PROVENANCE_KIT_COMMAND_UNUSABLE,
        logging.WARNING,
        line=KIT_PATH_REFUSED_LINE,
        file=file,
        why=why,
    )


def warn_scan_timeout(log: logging.Logger, file: str, seconds: float) -> None:
    """The ``WARNING:`` for the run *file* stopped after *seconds*."""
    emit(
        log,
        PROVENANCE_SCAN_UNUSABLE,
        logging.WARNING,
        line=SCAN_TIMEOUT_LINE,
        file=file,
        duration=whole_seconds(seconds),
    )


def warn_scan_exit(log: logging.Logger, file: str, status: int) -> None:
    """The ``WARNING:`` for the run *file* that exited *status*."""
    emit(
        log,
        PROVENANCE_SCAN_UNUSABLE,
        logging.WARNING,
        line=SCAN_EXIT_LINE,
        file=file,
        exit_code=status,
    )


def warn_scan_empty(log: logging.Logger, file: str) -> None:
    """The ``WARNING:`` for the run *file* that wrote nothing."""
    emit(
        log, PROVENANCE_SCAN_UNUSABLE, logging.WARNING, line=SCAN_EMPTY_LINE, file=file
    )


def warn_scan_start(log: logging.Logger, file: str, error: str) -> None:
    """The ``WARNING:`` for the run *file* whose program could not be
    started (*error*: the system's text, as one line)."""
    emit(
        log,
        PROVENANCE_SCAN_UNUSABLE,
        logging.WARNING,
        line=SCAN_START_LINE,
        file=file,
        error=error,
    )


def warn_not_scanned(log: logging.Logger, file: str, why: str) -> None:
    """The ``WARNING:`` for the model *file* the kit is not run on, *why*."""
    emit(
        log,
        PROVENANCE_SCAN_NO_EFFECT,
        logging.WARNING,
        line=NOT_SCANNED_LINE,
        file=file,
        why=why,
    )


def warn_not_compared(log: logging.Logger, file: str, bases: str, why: str) -> None:
    """The ``WARNING:`` for the declared base models *bases* (joined) of the
    model *file* no run compares with, *why*."""
    emit(
        log,
        PROVENANCE_SCAN_NO_EFFECT,
        logging.WARNING,
        line=NOT_COMPARED_LINE,
        file=file,
        base=bases,
        why=why,
    )


def warn_report_refused(log: logging.Logger, exc: BaseException) -> None:
    """The ``WARNING:`` for the output of a run that the report reader
    refused with *exc* (``json-malformed``, ``provenance-report-malformed``):
    its own line, said as a warning (the run goes on), with its code.

    Raises:
        pitloom.core.internal_error.InternalError: *exc* is uncoded, or its
            message has no ``WARNING`` line of its text (a twin missing).
    """
    text = str(exc)
    extra = relay_extra(code_of(exc), "WARNING", text)
    if extra is None:
        raise InternalError(
            f"{type(exc).__name__}: no WARNING line says a refused kit report"
        ) from exc
    log.warning("%s", text, extra=extra)


def say_kit_command(log: logging.Logger, command_line: str) -> None:
    """The ``INFO:`` command line of a run, as it starts."""
    say_summary(log, KIT_COMMAND, command_line=command_line)
