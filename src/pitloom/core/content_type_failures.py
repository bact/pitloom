# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The files ``magika`` raised on, said in one ``WARNING:``.

See also: :func:`pitloom.extract._file_headers.guess_content_type`, which
adds to them and takes the content type from the file extension.
"""

from __future__ import annotations

import logging
from pathlib import Path

from pitloom.core.optional_libraries import MAGIKA
from pitloom.logging_config import once_path
from pitloom.messages import emit, failure_text, names_text
from pitloom.messages.libraries import LIBRARY_UNUSABLE, LIBRARY_UNUSABLE_FILES_LINE

log = logging.getLogger(__name__)


class ContentTypeFailures:
    """The files of one scan ``magika`` raised on, by the name a line gives
    them. *scope* is the project the names are relative to, if they are."""

    def __init__(self, scope: Path | None = None) -> None:
        self._scope = "" if scope is None else once_path(scope)
        self._files: set[str] = set()
        self._first = self._error = ""

    def add(self, file: str, exc: Exception) -> None:
        """*file*, on which ``magika`` raised *exc*. A file read twice (it
        ships at two paths) is one. The error said is that of the first file by
        name, kept as text: *exc* holds the file's bytes."""
        if not self._files or file < self._first:
            self._first = file
            self._error = failure_text(exc)
        self._files.add(file)

    def say(self) -> None:
        """Warn of the files, if any: the first few by name, then a count,
        with what the first one, by name, raised. The same files of the same
        project, scanned again, are said once a process."""
        if not self._files:
            return
        files = sorted(self._files)
        emit(
            log,
            LIBRARY_UNUSABLE,
            logging.WARNING,
            line=LIBRARY_UNUSABLE_FILES_LINE,
            once="\0".join(("library-unusable:magika-file", self._scope, *files)),
            module=MAGIKA.module,
            error=self._error,
            files=names_text(files),
        )
