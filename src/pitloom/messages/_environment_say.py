# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The errors of ``environment-unreadable``, the lines of its variants, and the
line that says which environment is described. Each error is a
:class:`~pitloom.messages.CodedRuntimeError`: a library caller of
``generate_env_sbom`` catches the :class:`RuntimeError` it always did.

See also: :mod:`pitloom.messages._environment` (the entry).
"""

from __future__ import annotations

import logging

from pitloom.core.internal_error import InternalError
from pitloom.core.json_encoding import parser_limit
from pitloom.messages._emit import CodedRuntimeError, emit
from pitloom.messages._environment import (
    ACTIVE_ENVIRONMENT_LINE,
    ENVIRONMENT_AMBIGUOUS,
    ENVIRONMENT_UNREADABLE,
    ENVIRONMENT_UNREADABLE_NO_PYTHON,
    ENVIRONMENT_UNREADABLE_PACKAGE,
    ENVIRONMENT_UNREADABLE_SEARCH_PATH,
    EXITED_LINE,
    GONE_LINES,
    NOT_INSTALLED_LINE,
    NOT_JSON_LINE,
    NOT_PARSED_LINE,
    NOT_RUN_LINE,
    OWN_ENVIRONMENT,
    PACKAGE_NAME_LINE,
    PACKAGE_VERSION_LINE,
    PASSED_OVER_LINES,
    SEARCH_PATH_LINE,
    SHAPE_LINE,
    SHAPE_PROBLEMS,
    TIMED_OUT_LINE,
)
from pitloom.messages._field_writers import whole_seconds
from pitloom.messages._summary import say_summary
from pitloom.messages._types import Line


def pipdeptree_exited(exit_code: int, last_output: str) -> CodedRuntimeError:
    """The error for ``pipdeptree`` exiting with *exit_code*, *last_output*
    its last line that is not blank
    (:data:`~pitloom.messages._environment.NO_OUTPUT` when none): masked,
    cut and escaped by the ``output`` field."""
    return CodedRuntimeError(
        ENVIRONMENT_UNREADABLE,
        line=EXITED_LINE,
        exit_code=exit_code,
        output=last_output,
    )


def environment_timed_out(python: str, seconds: float) -> CodedRuntimeError:
    """The error for *python*, asked for its packages or where they are, not
    answering within *seconds*."""
    return CodedRuntimeError(
        ENVIRONMENT_UNREADABLE,
        line=TIMED_OUT_LINE,
        file=python,
        duration=whole_seconds(seconds),
    )


def pipdeptree_not_installed() -> CodedRuntimeError:
    """The error for an interpreter that has no ``pipdeptree`` to run."""
    return CodedRuntimeError(ENVIRONMENT_UNREADABLE, line=NOT_INSTALLED_LINE)


def pipdeptree_not_run(exc: OSError) -> CodedRuntimeError:
    """The error for ``pipdeptree`` that could not be started: what *exc*
    reports, never its text, which names the path."""
    return CodedRuntimeError(ENVIRONMENT_UNREADABLE, line=NOT_RUN_LINE, failure=exc)


def pipdeptree_not_json(exc: ValueError | RecursionError) -> CodedRuntimeError:
    """The error for ``pipdeptree`` output that *exc*, what
    :func:`json.loads` raised, says is not JSON, or is over a limit of the
    parser (:func:`~pitloom.core.json_encoding.parser_limit`)."""
    limit = parser_limit(exc)
    line = NOT_JSON_LINE if limit is None else NOT_PARSED_LINE
    return CodedRuntimeError(ENVIRONMENT_UNREADABLE, line=line, failure=limit or exc)


def pipdeptree_shape(problem: str) -> CodedRuntimeError:
    """The error for JSON output that is not ``pipdeptree``'s flat list, for
    *problem*, one of :data:`SHAPE_PROBLEMS`.

    Raises:
        pitloom.core.internal_error.InternalError: *problem* is not one.
    """
    if problem not in SHAPE_PROBLEMS:
        raise InternalError(f"not a pipdeptree shape problem: {problem!r}")
    return CodedRuntimeError(ENVIRONMENT_UNREADABLE, line=SHAPE_LINE, why=problem)


def environment_gone(variable: str, folder: str, problem: str) -> CodedRuntimeError:
    """The error for *folder*, the active environment by the *variable* (one
    of :data:`~pitloom.messages._environment.GONE_LINES`), that cannot
    be used."""
    return CodedRuntimeError(
        ENVIRONMENT_UNREADABLE,
        line=GONE_LINES[variable],
        dir=folder,
        why=problem,
    )


def _warn_package(log: logging.Logger, line: Line, package: str) -> None:
    emit(
        log,
        ENVIRONMENT_UNREADABLE_PACKAGE,
        logging.WARNING,
        line=line,
        package=package,
    )


def warn_package_name_unusable(log: logging.Logger, *, package: str) -> None:
    """The ``WARNING:`` on *log* that *package*, the name ``pipdeptree`` gives
    (blank, shown as ``''``, or with U+FFFD), is none, so that it is left
    out."""
    _warn_package(log, PACKAGE_NAME_LINE, package.strip() or "''")


def warn_package_version_unusable(log: logging.Logger, *, package: str) -> None:
    """The ``WARNING:`` on *log* that the version ``pipdeptree`` gives of
    *package* holds U+FFFD, so that none is stated."""
    _warn_package(log, PACKAGE_VERSION_LINE, package)


def say_environment(log: logging.Logger, *, python: str, own: bool) -> None:
    """The ``INFO:`` on *log* that the environment described is that of the
    interpreter *python*: the one Pitloom runs in (*own*), or another."""
    if own:
        say_summary(log, OWN_ENVIRONMENT, file=python)
        return
    emit(
        log,
        ENVIRONMENT_AMBIGUOUS,
        logging.INFO,
        line=ACTIVE_ENVIRONMENT_LINE,
        file=python,
    )


def warn_environment_passed_over(
    log: logging.Logger, *, variable: str, folder: str
) -> None:
    """The ``WARNING:`` on *log* that *folder*, the active environment by the
    *variable* (one of ``PASSED_OVER_LINES``), holds no Python."""
    emit(
        log,
        ENVIRONMENT_UNREADABLE_NO_PYTHON,
        logging.WARNING,
        line=PASSED_OVER_LINES[variable],
        dir=folder,
    )


def warn_search_path_unknown(log: logging.Logger, *, python: str) -> None:
    """The ``WARNING:`` on *log* that the interpreter *python* of the active
    environment does not say where its packages are."""
    emit(
        log,
        ENVIRONMENT_UNREADABLE_SEARCH_PATH,
        logging.WARNING,
        line=SEARCH_PATH_LINE,
        file=python,
    )
