# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The checks of a model file named on its own: whether it is there and a
regular file (:func:`require_model_file`), whether its header can be read
(:func:`named_candidate`), and its refusal in the words every surface uses
(:func:`refuse_not_a_model`).

See also: :mod:`pitloom.extract._model_named` (its read, which re-exports
:func:`refuse_not_a_model` and :func:`require_model_file`).
"""

from __future__ import annotations

import dataclasses
import os
import stat
from pathlib import Path
from typing import NoReturn

from pitloom.core.lfs_pointer import refuse_named_pointer
from pitloom.core.path_probe import is_missing_errno
from pitloom.extract.ai_model import (
    LFS_POINTER_REASON,
    NotAModel,
    detect_ai_model_format_from_name,
    refusal_error,
)
from pitloom.extract.scan_candidates import ModelCandidate, ReaderGate
from pitloom.extract.scanner_project import local_model_candidate
from pitloom.messages import CodedValueError
from pitloom.messages.files import INPUT_USE, file_unreadable_os_error
from pitloom.messages.models import MODEL_WRONG_FORMAT, NOT_A_MODEL_LINE
from pitloom.messages.targets import MODEL_FILE_KIND, input_not_found

__all__ = ["named_candidate", "refuse_not_a_model", "require_model_file"]


def refuse_not_a_model(
    path: Path, exc: NotAModel, *, shown: str | None = None
) -> NoReturn:
    """Refuse the file at *path*, named on its own, that *exc* says is not a
    model, in the words every surface uses: a Git LFS pointer as
    :func:`~pitloom.core.lfs_pointer.refuse_named_pointer` says it, else
    :func:`~pitloom.extract.ai_model.refusal_error`. The error names the
    file *shown* (default: *path*).

    Raises:
        ValueError: Always (see :func:`~pitloom.extract.ai_model.refusal_error`).
    """
    if exc.reason == LFS_POINTER_REASON:
        refuse_named_pointer(path, exc, shown=shown)
    # shown is POSIX: a Path would write it with backslashes on Windows.
    named: str | os.PathLike[str] = path if shown is None else shown
    raise refusal_error(named, exc.model_format, str(exc)) from exc


def require_model_file(path: Path, shown: str | os.PathLike[str]) -> None:
    """Refuse the model file *path*, named on its own, when it does not
    exist (a link is followed), or is no regular file (a FIFO, whose open
    would wait for a writer; a device); the error names it *shown*. A path
    that is there but cannot be looked at is no missing file.

    Raises:
        pitloom.messages.CodedFileNotFoundError: ``input-not-found``.
        pitloom.messages.CodedValueError: ``model-wrong-format``, no regular
            file.
        pitloom.messages.CodedOSError: *path* cannot be looked at
            (``file-unreadable``).
    """
    try:
        found = os.stat(path)
    except OSError as exc:
        if not is_missing_errno(exc):
            raise file_unreadable_os_error(exc, file=shown, use=INPUT_USE) from exc
        raise input_not_found(MODEL_FILE_KIND, shown) from None
    if not stat.S_ISREG(found.st_mode):
        raise CodedValueError(MODEL_WRONG_FORMAT, line=NOT_A_MODEL_LINE, path=shown)


def named_candidate(
    path: Path, shown: str | None, gate: ReaderGate | None = None
) -> ModelCandidate:
    """The model file *path*, named on its own, as a candidate: the read of
    its header refused by the system is ``file-unreadable``, still an
    :class:`OSError`, naming it *shown* (default: *path*)."""
    candidate = local_model_candidate(path, shown=shown, gate=gate)

    def sniff() -> bytes:
        try:
            return candidate.sniff()
        except OSError as exc:
            if is_missing_errno(exc):
                raise
            raise file_unreadable_os_error(
                exc,
                file=candidate.physical_path,
                model_format=detect_ai_model_format_from_name(path.name),
            ) from exc

    return dataclasses.replace(candidate, sniff=sniff)
