# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Say what Pitloom could not settle about a dependency it lists: an extra gate
(``extra-gate-unusable``, ``extra-gate-ambiguous``) and a direct reference not
looked up on PyPI (``dependency-name-ambiguous``). No helper adds a prefix.

See also: :mod:`pitloom.messages._lock_say` (the skipped dependencies and lock
files), :mod:`pitloom.messages._dependency` (the entries).
"""

from __future__ import annotations

import logging
from collections.abc import Collection

from packaging.utils import canonicalize_name

from pitloom.messages._dependency import (
    DEPENDENCY_NAME_AMBIGUOUS,
    DIRECT_REFERENCE_LINE,
    EXTRA_GATE_AMBIGUOUS,
    EXTRA_GATE_UNUSABLE,
    GATE_LINE,
    JOINED_LINE,
    PARTIAL_GATE_LINE,
    SELF_GATE_LINE,
)
from pitloom.messages._emit import emit


def warn_extra_gate_unusable(
    log: logging.Logger, *, package: str, dependency: object, self_reference: bool
) -> None:
    """The one ``WARNING:`` on *log* that the extra marker of *dependency*
    (as declared), a requirement on *package*, cannot be isolated: recorded
    as required, or for a *self_reference*, the extras it requests
    (``extra-gate-unusable``)."""
    emit(
        log,
        EXTRA_GATE_UNUSABLE,
        logging.WARNING,
        line=SELF_GATE_LINE if self_reference else GATE_LINE,
        package=package,
        dependency=dependency,
    )


def warn_extra_gate_partial(
    log: logging.Logger, *, package: str, dependency: object, extras: Collection[str]
) -> None:
    """The one ``WARNING:`` on *log* that an extra condition in the marker of
    *dependency* (as declared), a requirement on *package*, cannot be
    isolated and is ignored, the dependency being optional for *extras*
    (``extra-gate-unusable``)."""
    emit(
        log,
        EXTRA_GATE_UNUSABLE,
        logging.WARNING,
        line=PARTIAL_GATE_LINE,
        package=package,
        dependency=dependency,
        extra_name=frozenset(extras),
    )


def warn_extra_gate_ambiguous(
    log: logging.Logger, *, dependency: object, extras: Collection[str]
) -> None:
    """The one ``WARNING:`` on *log* that *dependency* needs *extras*
    together and is recorded as optional for any of them
    (``extra-gate-ambiguous``)."""
    emit(
        log,
        EXTRA_GATE_AMBIGUOUS,
        logging.WARNING,
        line=JOINED_LINE,
        dependency=dependency,
        extra_name=frozenset(extras),
    )


def say_direct_reference(log: logging.Logger, package: str, *, said: set[str]) -> None:
    """The one ``INFO:`` on *log* that *package*, a direct reference, is not
    looked up on PyPI (``dependency-name-ambiguous``): once per package, by
    its PEP 503 name, in the memo *said* the caller keeps per document. The
    caller says it only online, and never for a registry requirement."""
    key = canonicalize_name(package)
    if key in said:
        return
    said.add(key)
    emit(
        log,
        DEPENDENCY_NAME_AMBIGUOUS,
        logging.INFO,
        line=DIRECT_REFERENCE_LINE,
        package=package,
    )
