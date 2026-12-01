# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Saying the Model Provenance Kit report lines
(:mod:`pitloom.messages._provenance_report`).

See also: :mod:`pitloom.enrich.provenance_kit` (their one caller).
"""

from __future__ import annotations

import logging

from pitloom.messages._emit import CodedValueError, emit
from pitloom.messages._provenance_report import (
    BASE_MODEL_AMBIGUOUS,
    BASE_MODEL_CONFLICT,
    LOCAL_OTHER_LINE,
    MODEL_CONFIG_CONFLICT,
    NOT_A_REPORT_LINE,
    NOT_MATCHED_LINE,
    PROVENANCE_REPORT_MALFORMED,
    PROVENANCE_REPORT_NO_EFFECT,
    SHORT_NAME_LINE,
    UNCONFIRMED_SUMMARY,
    UNDECLARED_LINE,
)
from pitloom.messages._summary import say_summary

__all__ = [
    "not_a_report_error",
    "say_unconfirmed",
    "warn_config_conflict",
    "warn_local_other",
    "warn_not_matched",
    "warn_report_unbound",
    "warn_short_name",
    "warn_undeclared",
]


def not_a_report_error(file: str, report_key: str) -> CodedValueError:
    """The error to raise for the report *file* whose *report_key* (a path
    of known keys, or ``top level``) is missing or of the wrong type."""
    return CodedValueError(
        PROVENANCE_REPORT_MALFORMED,
        line=NOT_A_REPORT_LINE,
        file=file,
        report_key=report_key,
    )


def warn_report_unbound(log: logging.Logger, file: str, subject: str) -> None:
    """The ``WARNING:`` for the report *file* whose *subject* names no model."""
    emit(log, PROVENANCE_REPORT_NO_EFFECT, logging.WARNING, file=file, subject=subject)


def warn_undeclared(log: logging.Logger, file: str, name: str, reference: str) -> None:
    """The ``WARNING:`` for model *name* whose report *file* confirms *reference*,
    no declared base model."""
    emit(
        log,
        BASE_MODEL_CONFLICT,
        logging.WARNING,
        line=UNDECLARED_LINE,
        file=file,
        name=name,
        kit_model=reference,
    )


def warn_not_matched(log: logging.Logger, file: str, name: str, base: str) -> None:
    """The ``WARNING:`` for model *name* whose report *file* rules out its
    declared base model *base*."""
    emit(
        log,
        BASE_MODEL_CONFLICT,
        logging.WARNING,
        line=NOT_MATCHED_LINE,
        file=file,
        name=name,
        base=base,
    )


def warn_short_name(log: logging.Logger, file: str, reference: str, base: str) -> None:
    """The ``WARNING:`` for the report *file*'s short-named *reference* that may
    or may not be the declared base model *base*."""
    emit(
        log,
        BASE_MODEL_AMBIGUOUS,
        logging.WARNING,
        line=SHORT_NAME_LINE,
        file=file,
        kit_model=reference,
        base=base,
    )


def warn_local_other(log: logging.Logger, file: str, name: str) -> None:
    """The ``WARNING:`` for model *name* compared, in the report *file*, with
    a model named by a local path."""
    emit(
        log,
        BASE_MODEL_AMBIGUOUS,
        logging.WARNING,
        line=LOCAL_OTHER_LINE,
        file=file,
        name=name,
    )


def warn_config_conflict(
    log: logging.Logger, file: str, name: str, inconsistencies: str
) -> None:
    """The ``WARNING:`` for model *name* whose config the report *file*
    finds contradicted by its weights (*inconsistencies*, joined)."""
    emit(
        log,
        MODEL_CONFIG_CONFLICT,
        logging.WARNING,
        file=file,
        name=name,
        inconsistencies=inconsistencies,
    )


def say_unconfirmed(log: logging.Logger, file: str, name: str, number: int) -> None:
    """The ``INFO:`` count of the report *file*'s candidates for model *name*
    the weights do not confirm."""
    say_summary(log, UNCONFIRMED_SUMMARY, file=file, number=number, name=name)
