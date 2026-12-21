# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Saying the lines of what a Model Provenance Kit run reported
(:mod:`pitloom.messages._provenance_match`).

See also: :mod:`pitloom.enrich.provenance_kit._enricher` and
:mod:`pitloom.enrich.provenance_kit._runner` (their callers).
"""

from __future__ import annotations

import logging

from pitloom.messages._emit import emit
from pitloom.messages._provenance_match import (
    BASE_MODEL_AMBIGUOUS,
    BASE_MODEL_CONFLICT,
    CONFIG_LINE,
    MODEL_CONFIG_CONFLICT,
    NOT_A_REPORT_LINE,
    NOT_MATCHED_LINE,
    OWN_NAME_LINE,
    PROVENANCE_REPORT_MALFORMED,
    REPORT_NOT_JSON_LINE,
    REPORT_NOT_OBJECT_LINE,
    REPORT_TOO_DEEP_LINE,
    SHORT_NAME_LINE,
    UNATTRIBUTED_LINE,
    UNCONFIRMED_SUMMARY,
    UNDECLARED_LINE,
    UNNAMED_LINE,
)
from pitloom.messages._summary import say_summary

__all__ = [
    "say_own_name",
    "say_unconfirmed",
    "warn_config_conflict",
    "warn_not_a_report",
    "warn_not_matched",
    "warn_report_not_json",
    "warn_report_not_object",
    "warn_report_too_deep",
    "warn_short_name",
    "warn_undeclared",
    "warn_unnamed",
]


def warn_report_not_json(log: logging.Logger, file: str, failure: Exception) -> None:
    """The ``WARNING:`` for the run *file* whose output is no JSON
    (*failure*: what the parser raised)."""
    emit(
        log,
        PROVENANCE_REPORT_MALFORMED,
        logging.WARNING,
        line=REPORT_NOT_JSON_LINE,
        file=file,
        failure=failure,
    )


def warn_report_not_object(log: logging.Logger, file: str) -> None:
    """The ``WARNING:`` for the run *file* whose output is no JSON object."""
    emit(
        log,
        PROVENANCE_REPORT_MALFORMED,
        logging.WARNING,
        line=REPORT_NOT_OBJECT_LINE,
        file=file,
    )


def warn_report_too_deep(log: logging.Logger, file: str, levels: int) -> None:
    """The ``WARNING:`` for the run *file* whose output nests deeper than
    *levels* levels."""
    emit(
        log,
        PROVENANCE_REPORT_MALFORMED,
        logging.WARNING,
        line=REPORT_TOO_DEEP_LINE,
        file=file,
        number=levels,
    )


def warn_not_a_report(log: logging.Logger, file: str, report_key: str) -> None:
    """The ``WARNING:`` for the run *file* whose output lacks *report_key*
    (a path of known keys), or holds another type there."""
    emit(
        log,
        PROVENANCE_REPORT_MALFORMED,
        logging.WARNING,
        line=NOT_A_REPORT_LINE,
        file=file,
        report_key=report_key,
    )


def warn_undeclared(
    log: logging.Logger, file: str, name: str, kit_model: str, base: str
) -> None:
    """The ``WARNING:`` for model *name* (its file *file*) whose weights
    confirm *kit_model*, which is not its declared base model *base*."""
    emit(
        log,
        BASE_MODEL_CONFLICT,
        logging.WARNING,
        line=UNDECLARED_LINE,
        file=file,
        name=name,
        kit_model=kit_model,
        base=base,
    )


def warn_not_matched(log: logging.Logger, file: str, name: str, base: str) -> None:
    """The ``WARNING:`` for model *name* (its file *file*) whose weights
    rule out its declared base model *base*."""
    emit(
        log,
        BASE_MODEL_CONFLICT,
        logging.WARNING,
        line=NOT_MATCHED_LINE,
        file=file,
        name=name,
        base=base,
    )


def warn_short_name(log: logging.Logger, file: str, kit_model: str, base: str) -> None:
    """The ``WARNING:`` for the short-named *kit_model* that may or may not
    be the declared base model *base* of the model in *file*."""
    emit(
        log,
        BASE_MODEL_AMBIGUOUS,
        logging.WARNING,
        line=SHORT_NAME_LINE,
        file=file,
        kit_model=kit_model,
        base=base,
    )


def warn_unnamed(log: logging.Logger, file: str, name: str) -> None:
    """The ``WARNING:`` for model *name* (its file *file*) matched with a
    model the kit names by no Hugging Face model id."""
    emit(
        log,
        BASE_MODEL_AMBIGUOUS,
        logging.WARNING,
        line=UNNAMED_LINE,
        file=file,
        name=name,
    )


def say_own_name(log: logging.Logger, file: str, name: str, kit_model: str) -> None:
    """The ``INFO:`` for model *name* (its file *file*) matched with
    *kit_model*, which is its own name."""
    emit(
        log,
        BASE_MODEL_AMBIGUOUS,
        logging.INFO,
        line=OWN_NAME_LINE,
        file=file,
        name=name,
        kit_model=kit_model,
    )


def warn_unattributed(log: logging.Logger, file: str, why: str) -> None:
    """The ``WARNING:`` for a run of the model *file*'s directory, which
    holds several weights the kit loads, that cannot be tied to *file*
    (*why*: the run and the reason, in fixed words)."""
    emit(
        log,
        BASE_MODEL_AMBIGUOUS,
        logging.WARNING,
        line=UNATTRIBUTED_LINE,
        file=file,
        why=why,
    )


def warn_config_conflict(
    log: logging.Logger, file: str, name: str, inconsistencies: str
) -> None:
    """The ``WARNING:`` for model *name* (its file *file*) whose config the
    kit finds its weights contradict (*inconsistencies*: each, joined)."""
    emit(
        log,
        MODEL_CONFIG_CONFLICT,
        logging.WARNING,
        line=CONFIG_LINE,
        file=file,
        name=name,
        inconsistencies=inconsistencies,
    )


def say_unconfirmed(log: logging.Logger, file: str, name: str, number: int) -> None:
    """The ``INFO:`` count of the candidates for model *name* (its file
    *file*) the weights do not confirm."""
    say_summary(log, UNCONFIRMED_SUMMARY, file=file, name=name, number=number)
