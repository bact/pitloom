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

from pitloom.messages._emit import (
    CodedFileNotFoundError,
    CodedRuntimeError,
    CodedValueError,
    emit,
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
    OFFLINE_COMPARE_LINE,
    PROVENANCE_KIT_COMMAND_UNUSABLE,
    PROVENANCE_KIT_MISSING,
    PROVENANCE_KIT_UNSUPPORTED,
    PROVENANCE_SCAN_NO_EFFECT,
    PROVENANCE_SCAN_OFFLINE,
    PROVENANCE_SCAN_START_UNUSABLE,
    PROVENANCE_SCAN_UNSAFE,
    PROVENANCE_SCAN_UNUSABLE,
    SCAN_BROKEN_LINE,
    SCAN_EMPTY_LINE,
    SCAN_EXIT_LINE,
    SCAN_HELD_OPEN_LINE,
    SCAN_NO_SIGNALS_LINE,
    SCAN_NOT_STOPPED_LINE,
    SCAN_TIMEOUT_LINE,
)
from pitloom.messages._summary import say_summary

__all__ = [
    "kit_command_refused",
    "kit_missing",
    "kit_not_started",
    "kit_on_path_refused",
    "say_kit_command",
    "say_offline_compare",
    "warn_kit_unsupported",
    "warn_not_compared",
    "warn_not_scanned",
    "warn_scan_broken",
    "warn_scan_empty",
    "warn_scan_exit",
    "warn_scan_held_open",
    "warn_scan_no_signals",
    "warn_scan_not_stopped",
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


def warn_kit_unsupported(
    log: logging.Logger,
    version: str | None,
    kit_versions: str,
    *,
    comparable: bool = True,
) -> None:
    """The ``WARNING:`` that the kit's *version* (``None``: not told) is not
    one of *kit_versions*, the versions Pitloom supports; not
    *comparable*: *version*, as stated, is no PEP 440 version."""
    if version is None:
        emit(
            log,
            PROVENANCE_KIT_UNSUPPORTED,
            logging.WARNING,
            line=KIT_UNKNOWN_VERSION_LINE,
            kit_versions=kit_versions,
        )
        return
    emit(
        log,
        PROVENANCE_KIT_UNSUPPORTED,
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


def warn_not_compared(log: logging.Logger, file: str, base: str, why: str) -> None:
    """The ``WARNING:`` for the declared base model *base* of the model
    *file* that no run compares with, *why*: each one that is not compared
    (one that names no Hub model, one not cached, any with a refused
    ``HF_ENDPOINT``, or each other than the one compared), said once."""
    emit(
        log,
        PROVENANCE_SCAN_NO_EFFECT,
        logging.WARNING,
        line=NOT_COMPARED_LINE,
        file=file,
        base=base,
        why=why,
    )


def say_offline_compare(log: logging.Logger, file: str, base: str) -> None:
    """The ``INFO:`` for the model *file* compared with its declared base
    model *base* from the local cache though offline mode is on: said
    after the compare gave a report."""
    emit(
        log,
        PROVENANCE_SCAN_OFFLINE,
        logging.INFO,
        line=OFFLINE_COMPARE_LINE,
        file=file,
        base=base,
    )


def warn_scan_not_stopped(log: logging.Logger, file: str, failure: OSError) -> None:
    """The ``WARNING:`` for the run *file* that was killed and is still
    running (*failure*: what the bounded wait reported)."""
    emit(
        log,
        PROVENANCE_SCAN_UNUSABLE,
        logging.WARNING,
        line=SCAN_NOT_STOPPED_LINE,
        file=file,
        failure=failure,
    )


def warn_scan_no_signals(log: logging.Logger, file: str) -> None:
    """The ``WARNING:`` for the scan *file* whose report says the kit
    computed no weight signals."""
    emit(
        log,
        PROVENANCE_SCAN_UNUSABLE,
        logging.WARNING,
        line=SCAN_NO_SIGNALS_LINE,
        file=file,
    )


def warn_scan_held_open(log: logging.Logger, file: str, seconds: float) -> None:
    """The ``WARNING:`` for the run *file* whose output a process it started
    still held *seconds* after its exit."""
    emit(
        log,
        PROVENANCE_SCAN_UNSAFE,
        logging.WARNING,
        line=SCAN_HELD_OPEN_LINE,
        file=file,
        duration=whole_seconds(seconds),
    )


def say_kit_command(log: logging.Logger, command_line: str) -> None:
    """The ``INFO:`` command line of a run, as it starts."""
    say_summary(log, KIT_COMMAND, command_line=command_line)
