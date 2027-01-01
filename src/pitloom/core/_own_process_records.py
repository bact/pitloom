# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The log records of a process that Pitloom started to run its own code: kept
there (:class:`KeptRecords`), and said again in the process that asked
(:func:`say_again`), by the same logger, at the same level, with the same
code, so nothing tells where the work was done.

What is said once per process (:func:`~pitloom.logging_config.log_once`) stays
so: the asking process gives the keys it said, and gets the new ones.

See also: :mod:`pitloom.core._own_process_child` and
:mod:`pitloom.core.own_process` (the two processes).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from typing import Final

from pitloom.logging_config import CODE_ATTR, KIND_ATTR

__all__ = ["KeptRecords", "LogLevels", "keeping_records", "log_levels", "say_again"]

#: The levels in force of the root logger and of the ``pitloom`` one, and
#: whether the root logger has a handler: one of a library's reaches that only.
LogLevels = tuple[int, int, bool]
#: A record as it travels: its logger, level, text, and the attributes kept.
_Record = tuple[str, int, str, dict[str, str]]

_KEPT_ATTRS: Final = (CODE_ATTR, KIND_ATTR)
_TRACEBACK: Final = logging.Formatter()


def log_levels() -> LogLevels:
    """The levels a process asked to work for this one logs at."""
    return (
        logging.getLogger().getEffectiveLevel(),
        logging.getLogger("pitloom").getEffectiveLevel(),
        bool(logging.getLogger().handlers),
    )


class KeptRecords(logging.Handler):
    """Every record that reaches the logger it is a handler of, in order."""

    def __init__(self) -> None:
        super().__init__()
        self.records: list[_Record] = []

    def emit(self, record: logging.LogRecord) -> None:
        text = record.getMessage()
        if record.exc_info:
            text = f"{text}\n{_TRACEBACK.formatException(record.exc_info)}"
        given = {name: getattr(record, name, None) for name in _KEPT_ATTRS}
        attrs = {name: value for name, value in given.items() if isinstance(value, str)}
        self.records.append((record.name, record.levelno, text, attrs))


@contextmanager
def keeping_records(levels: LogLevels) -> Iterator[KeptRecords]:
    """Within the block, every record at *levels* that a handler of the
    asking process gets is kept, and none is written here. One that no handler
    gets, a library's where the root logger has none, is left to
    :data:`logging.lastResort` here as it is there: what listens to the
    standard error of that library's call takes it."""
    root, ours = logging.getLogger(), logging.getLogger("pitloom")
    before = (root.level, ours.level, root.handlers[:], ours.handlers[:])
    kept = KeptRecords()
    root.setLevel(levels[0])
    ours.setLevel(levels[1])
    to_root: list[logging.Handler] = [kept] if levels[2] else []
    to_ours: list[logging.Handler] = [] if levels[2] else [kept]
    root.handlers, ours.handlers = to_root, to_ours
    try:
        yield kept
    finally:
        root.setLevel(before[0])
        ours.setLevel(before[1])
        root.handlers, ours.handlers = before[2], before[3]


def say_again(records: Iterable[_Record]) -> None:
    """Hand each of *records* to its logger in this process, where that logs
    at its level."""
    for name, level, text, attrs in records:
        log = logging.getLogger(name)
        if log.isEnabledFor(level):
            given = (text, (), None)
            log.handle(log.makeRecord(name, level, "", 0, *given, extra=dict(attrs)))
