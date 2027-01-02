# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a process that Pitloom starts to run its own code does
(:mod:`pitloom.core.own_process`): one line of JSON on the standard input
names a function of Pitloom's and its argument; :data:`READY` and one JSON
document answer on the standard output, which nothing else writes to (what
the function prints goes to the standard error).

The asking process kills this one when it takes too long. If that process is
gone, this one ends itself a little after the limit (:data:`GRACE_SECONDS`),
from a thread that needs no Python code to run.

See also: :mod:`pitloom.core._own_process_records` (the log records).
"""

from __future__ import annotations

import faulthandler
import importlib
import io
import json
import os
import sys
import threading
from collections.abc import Callable, Mapping
from contextlib import ExitStack
from typing import Any, Final, TypedDict, cast

from pitloom.core._own_process_records import LogLevels, keeping_records
from pitloom.core._package_on_first_use import run_packages_on_first_use
from pitloom.core.clone_mark import reading_remote_clone
from pitloom.core.internal_error import InternalError
from pitloom.core.process_memory import limit_own_memory
from pitloom.logging_config import mark_said_once, said_once
from pitloom.messages import advice_surface

__all__ = ["GRACE_SECONDS", "READY", "Answer", "Asked", "Clone", "answer", "main"]

#: What the answer starts with: this process runs Pitloom.
READY: Final = b"pitloom-answer\n"

#: Seconds after the limit at which this process ends itself.
GRACE_SECONDS: Final = 10.0


class Clone(TypedDict):
    """The clone that is read, as
    :func:`~pitloom.core.clone_mark.reading_remote_clone` takes it."""

    root: str | None
    trusted: bool
    url: str | None


class Asked(TypedDict):
    """What is asked, as JSON."""

    #: ``sys.path``, which what starts this process sets first.
    path: list[str]
    #: Whether the project's code runs: the package is then imported whole.
    runs_project_code: bool
    #: ``module:function``; it takes *argument* and returns a JSON value.
    function: str
    argument: Mapping[str, Any]
    clone: Clone | None
    #: What :func:`~pitloom.logging_config.log_once` said there.
    said: list[tuple[str, str]]
    surface: str
    levels: LogLevels
    seconds: float
    #: The most bytes of memory it may hold, if there is a limit.
    memory_limit: int | None


class Answer(TypedDict):
    """What is answered, as JSON."""

    value: Any
    records: list[Any]
    said: list[tuple[str, str]]
    #: The text of an :class:`~pitloom.core.internal_error.InternalError`.
    internal: str | None


def _function(name: str) -> Callable[[Mapping[str, Any]], Any]:
    module, _, attribute = name.partition(":")
    found = getattr(importlib.import_module(module), attribute)
    return cast("Callable[[Mapping[str, Any]], Any]", found)


def answer(asked: Asked) -> Answer:
    """What is answered to *asked*, the log records of the work with it."""
    before = {(pair[0], pair[1]) for pair in asked["said"]}
    mark_said_once(before)
    clone = asked["clone"]
    root, ours, handled = asked["levels"]
    value, internal = None, None
    with ExitStack() as stack:
        if clone is not None:
            stack.enter_context(
                reading_remote_clone(
                    clone["root"], trust_model_files=clone["trusted"], url=clone["url"]
                )
            )
        stack.enter_context(advice_surface(asked["surface"]))
        kept = stack.enter_context(keeping_records((root, ours, handled)))
        try:
            value = _function(asked["function"])(asked["argument"])
        except InternalError as exc:
            internal = str(exc)
    return Answer(
        value=value,
        records=list(kept.records),
        said=sorted(said_once() - before),
        internal=internal,
    )


def main(asked: Asked, *, light: bool) -> None:
    """Answer *asked*, once; *light*: the package is in place without its
    ``__init__`` run."""
    if asked["memory_limit"] is not None:
        limit_own_memory(asked["memory_limit"])
    if light:
        run_packages_on_first_use()
    out = os.dup(1)
    os.dup2(2, 1)
    if isinstance(sys.stdout, io.TextIOWrapper):  # in order, and none lost by a kill
        sys.stdout.reconfigure(line_buffering=True)
    # Kept open: the thread that ends this process writes to it.
    # pylint: disable-next=consider-using-with
    nowhere = open(os.devnull, "wb")  # noqa: SIM115
    faulthandler.dump_traceback_later(
        min(asked["seconds"] + GRACE_SECONDS, threading.TIMEOUT_MAX),
        exit=True,
        file=nowhere,
    )
    with os.fdopen(out, "wb") as reply:
        reply.write(READY)
        reply.flush()
        found = answer(asked)
        sys.stdout.flush()
        reply.write(json.dumps(found).encode("ascii"))
