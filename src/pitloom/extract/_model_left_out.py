# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The model candidates a folder named for its one model leaves out, and why
(:class:`LeftOut`): a file whose header, a directory whose marker or a bundle
whose listing the system refused, a link out of the folder. When the folder
has a model each is said in its ``WARNING:``; when it has none, one of them
is why, so it is the ``ERROR:`` that ends the run, said once.

See also: :mod:`pitloom.extract._model_folder` and
:mod:`pitloom.extract._model_named` (which read a folder with one), and
:mod:`pitloom.extract._model_link_out` (the links out).
"""

from __future__ import annotations

import functools
import logging
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.path_confine import NotRegularFileError, OutsideRootError
from pitloom.core.path_probe import is_missing_errno
from pitloom.messages.file_discovery import warn_dir_unlistable
from pitloom.messages.files import (
    DISCOVERY_USE,
    dir_unlistable_error,
    file_unreadable_error,
    warn_file_unreadable,
)

__all__ = ["Cause", "LeftOut"]

#: An error of an open that says the path is no candidate, not one refused.
_NO_CANDIDATE: Final = (NotRegularFileError, OutsideRootError)


@dataclass(frozen=True)
class Cause:
    """Why one candidate is left out: what a line names it (*shown*),
    whether the system *refused* it (else it is a link out), its
    ``WARNING:`` said by *warn* and its ``ERROR:`` made by *error*."""

    shown: str
    refused: bool
    warn: Callable[[], None]
    error: Callable[[], Exception]


class LeftOut:
    """The candidates one read of a folder leaves out, each once by its key,
    held until the read knows whether the folder has a model."""

    def __init__(self, log: logging.Logger) -> None:
        self._log = log
        self._held: dict[str, Cause] = {}
        self._keys: set[str] = set()

    def add(self, key: str, cause: Cause) -> None:
        """Hold *cause*, unless one of *key* was held before."""
        if key not in self._keys:
            self._keys.add(key)
            self._held[key] = cause

    def unread(self, shown: str, exc: OSError, model_format: AiModelFormat) -> None:
        """Hold the file *shown*, a candidate of *model_format* whose header
        *exc* stopped Pitloom reading; none when it is absent or no file the
        system refused (a FIFO, a file out of a Git URL's clone)."""
        if isinstance(exc, _NO_CANDIDATE) or is_missing_errno(exc):
            return
        warn = functools.partial(
            warn_file_unreadable, self._log, exc, file=shown, model_format=model_format
        )
        error = functools.partial(
            file_unreadable_error, exc, file=shown, model_format=model_format
        )
        self.add(f"file:{shown}", Cause(shown, True, warn, error))

    def unlisted(self, directory: Path, shown: str) -> None:
        """Hold *directory* (named *shown*), not recognised as a model, when
        the system refuses its listing: nothing in it was seen."""
        try:
            os.scandir(directory).close()
        except OSError as exc:
            if not is_missing_errno(exc):
                self.add(f"dir:{shown}", self._unlistable(shown, exc))

    def _unlistable(self, shown: str, exc: OSError) -> Cause:
        """The cause of the directory *shown*, whose listing raised *exc*."""
        warn = functools.partial(
            warn_dir_unlistable, self._log, exc, directory=shown, use=DISCOVERY_USE
        )
        error = functools.partial(
            dir_unlistable_error, exc, directory=shown, use=DISCOVERY_USE
        )
        return Cause(shown, True, warn, error)

    def say(self) -> None:
        """Say each held in its ``WARNING:``: the folder's read goes on
        without them, or ends for another cause."""
        held, self._held = self._held, {}
        for cause in held.values():
            cause.warn()

    def refuse(self) -> None:
        """End the read of a folder with no model for its first held cause
        (one the system refused before a link out, then by name), the others
        said; return when none is held.

        Raises:
            pitloom.messages.CodedValueError: There is one:
                ``file-unreadable``, ``dir-unlistable``,
                ``file-unreadable/outside-model`` or
                ``file-unreadable/linked-hub-repo``.
        """
        if not self._held:
            return
        held = self._held
        first = min(held, key=lambda key: (not held[key].refused, held[key].shown))
        cause = held.pop(first)
        self.say()
        raise cause.error()
