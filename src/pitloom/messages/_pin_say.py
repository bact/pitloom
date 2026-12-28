# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Saying that a pin gave way: a placeholder pin read as no pin
(:func:`say_declared_placeholder`, :func:`say_locked_placeholder`), and an
exact pin for another environment (:func:`say_pin_not_here`). Each once per
package, in a memo of the caller's.

See also: :mod:`pitloom.messages._dependency` (the entries),
:mod:`pitloom.messages._lock_say` (the other lines of a dependency).
"""

from __future__ import annotations

import logging
from typing import Literal

from packaging.utils import canonicalize_name

from pitloom.messages._dependency_pins import (
    DECLARED_PIN_OVER_PLACEHOLDER_LINE,
    DECLARED_PLACEHOLDER_LINE,
    DEPENDENCY_PIN_NOT_HERE,
    DEPENDENCY_PIN_PLACEHOLDER,
    LOCKED_PLACEHOLDER_LINE,
    PIN_NOT_HERE_LINE,
    PLACEHOLDER_DROPPED_LINE,
)
from pitloom.messages._emit import emit


def _first_time(package: str, said: set[str], about: str = "") -> bool:
    """Whether *package*, by its PEP 503 name, is not yet in the memo
    *said*; adds it. *about* keeps a line of its own apart from the others
    that share the memo."""
    key = canonicalize_name(package) + about
    if key in said:
        return False
    said.add(key)
    return True


def say_declared_placeholder(
    log: logging.Logger,
    package: str,
    dropped: str,
    *,
    said: set[str],
    kept: str | None = None,
    kept_from: Literal["locked", "declared"] = "locked",
) -> None:
    """The one ``INFO:`` on *log* that *package*'s declared placeholder pin
    *dropped* (``===UNKNOWN``) was dropped from its requirement
    (``dependency-pin-conflict/placeholder``): the *kept_from* version
    *kept* stands, or, with *kept* ``None``, the rest of the requirement is
    read as declared. Once per package, by its PEP 503 name, in the memo
    *said* the caller keeps per document."""
    if not _first_time(package, said):
        return
    if kept is None:
        emit(
            log,
            DEPENDENCY_PIN_PLACEHOLDER,
            logging.INFO,
            line=PLACEHOLDER_DROPPED_LINE,
            package=package,
            dropped=dropped,
        )
        return
    emit(
        log,
        DEPENDENCY_PIN_PLACEHOLDER,
        logging.INFO,
        line=DECLARED_PLACEHOLDER_LINE
        if kept_from == "locked"
        else DECLARED_PIN_OVER_PLACEHOLDER_LINE,
        package=package,
        kept=kept,
        dropped=dropped,
    )


def say_pin_not_here(
    log: logging.Logger, package: str, dropped: str, *, kept: str, said: set[str]
) -> None:
    """The one ``INFO:`` on *log* that *package*'s declared exact pin
    *dropped* has an environment marker false here, so the locked version
    *kept* stands (``dependency-pin-conflict/marker``). Once per package,
    by its PEP 503 name, in the memo *said* the caller keeps per
    document."""
    if _first_time(package, said, " marker"):
        emit(
            log,
            DEPENDENCY_PIN_NOT_HERE,
            logging.INFO,
            line=PIN_NOT_HERE_LINE,
            package=package,
            kept=kept,
            dropped=dropped,
        )


def say_locked_placeholder(
    log: logging.Logger,
    file: str,
    package: str,
    dropped: str,
    *,
    said: set[str],
) -> None:
    """The one ``INFO:`` on *log* that lock *file*'s placeholder pin
    *dropped* (``===UNKNOWN``) for *package* is read as no pin
    (``dependency-pin-conflict/placeholder``): once per package, by its
    PEP 503 name, in the memo *said* the caller keeps per file read."""
    if _first_time(package, said):
        emit(
            log,
            DEPENDENCY_PIN_PLACEHOLDER,
            logging.INFO,
            line=LOCKED_PLACEHOLDER_LINE,
            file=file,
            package=package,
            dropped=dropped,
        )
