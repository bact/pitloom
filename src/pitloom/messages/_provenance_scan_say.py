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
from pitloom.messages._emit import (
    CodedFileNotFoundError,
    CodedRuntimeError,
    CodedValueError,
    code_of,
    emit,
    relay_extra,
)
from pitloom.messages._field_writers import whole_seconds
from pitloom.messages._provenance_scan import (
    KIT_COMMAND,
    KIT_COMMAND_REFUSED_LINE,
    KIT_PATH_REFUSED_LINE,
    KIT_UNCOMPARABLE_LINE,
    KIT_UNKNOWN_VERSION_LINE,
    KIT_UNTESTED_LINE,
    NOT_COMPARED_LINE,
    NOT_SCANNED_LINE,
    PROVENANCE_KIT_COMMAND_UNUSABLE,
    PROVENANCE_KIT_MISSING,
    PROVENANCE_KIT_UNTESTED,
    PROVENANCE_SCAN_NO_EFFECT,
    PROVENANCE_SCAN_START_UNUSABLE,
    PROVENANCE_SCAN_UNUSABLE,
    SCAN_BROKEN_LINE,
    SCAN_EMPTY_LINE,
    SCAN_EXIT_LINE,
    SCAN_TIMEOUT_LINE,
)
from pitloom.messages._summary import say_summary

__all__ = [
    "kit_command_refused",
    "kit_missing",
    "kit_not_started",
    "kit_on_path_refused",
    "say_kit_command",
    "warn_kit_untested",
    "warn_not_compared",
    "warn_not_scanned",
    "warn_report_refused",
    "warn_scan_broken",
    "warn_scan_empty",
    "warn_scan_exit",
    "warn_scan_timeout",
]


def kit_missing() -> CodedFileNotFoundError:
    """The error to raise when no ``provenancekit`` is on ``PATH``."""
    return CodedFileNotFoundError(PROVENANCE_KIT_MISSING)


def kit_command_refused(file: str, why: str) -> CodedValueError:
    """The error to raise for the ``--provenance-kit-command`` *file* not
    run, *why*."""
    return CodedValueError(
        PROVENANCE_KIT_COMMAND_UNUSABLE,
        line=KIT_COMMAND_REFUSED_LINE,
        file=file,
        why=why,
    )


def kit_on_path_refused(file: str, why: str) -> CodedValueError:
    """The error to raise for the ``provenancekit`` *file* ``PATH`` names,
    not run, *why*."""
    return CodedValueError(
        PROVENANCE_KIT_COMMAND_UNUSABLE,
        line=KIT_PATH_REFUSED_LINE,
        file=file,
        why=why,
    )


def kit_not_started(file: str, failure: OSError) -> CodedRuntimeError:
    """The error to raise for the kit's executable *file*, which the system
    would not start (*failure*: what it raised)."""
    return CodedRuntimeError(PROVENANCE_SCAN_START_UNUSABLE, file=file, failure=failure)


def warn_kit_untested(
    log: logging.Logger,
    version: str | None,
    kit_versions: str,
    *,
    comparable: bool = True,
) -> None:
    """The ``WARNING:`` that the kit's *version* (``None``: not told) is not
    one of *kit_versions*, the versions Pitloom was tested with; not
    *comparable*: *version*, as stated, is no PEP 440 version."""
    if version is None:
        emit(
            log,
            PROVENANCE_KIT_UNTESTED,
            logging.WARNING,
            line=KIT_UNKNOWN_VERSION_LINE,
            kit_versions=kit_versions,
        )
        return
    emit(
        log,
        PROVENANCE_KIT_UNTESTED,
        logging.WARNING,
        line=KIT_UNTESTED_LINE if comparable else KIT_UNCOMPARABLE_LINE,
        version=version,
        kit_versions=kit_versions,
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


def warn_scan_broken(log: logging.Logger, file: str, failure: OSError) -> None:
    """The ``WARNING:`` for the run *file* that failed after its program
    started (*failure*: what the system raised)."""
    emit(
        log,
        PROVENANCE_SCAN_UNUSABLE,
        logging.WARNING,
        line=SCAN_BROKEN_LINE,
        file=file,
        failure=failure,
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
