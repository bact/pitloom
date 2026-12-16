# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The messages the AI model scanner logs, on the scanner's logger: why a
confirmed model was not read (:func:`say_unread`), why a file is not one
(:func:`say_not_a_model`), what a reader logged, said again
(:func:`relog_reader_records`), and the text helpers they use.

See also: :mod:`pitloom.extract.scanner`.
"""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Iterable
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.provenance import provenance_source
from pitloom.core.run_settings import SETTING_READER_FIELD_LIMIT
from pitloom.extract._reader_relay import named_stably, relay
from pitloom.extract._source_outcomes import library_missing
from pitloom.extract.ai_model import LFS_POINTER_REASON, NotAModel
from pitloom.extract.ai_model.limits import ModelLimitExceeded, field_cap
from pitloom.extract.ai_model.reader_requirements import REQUIREMENTS
from pitloom.logging_config import escape_controls, loggable, one_line
from pitloom.messages import (
    FIELDS,
    RELAY_FRAME,
    code_of,
    emit,
)
from pitloom.messages.files import Cap, over_cap_of, reached_cap_of, warn_over_cap
from pitloom.messages.models import (
    LFS_POINTER_MALFORMED,
    LIBRARY_MISSING,
    LIBRARY_UNUSABLE,
    MODEL_UNREADABLE,
    MODEL_WRONG_FORMAT,
)

if TYPE_CHECKING:
    from pitloom.extract.scan_candidates import ModelCandidate

#: The level of every line said here but a pointer's ``--debug`` one.
_WARNING = logging.WARNING


def _path_forms(path: Path) -> list[str]:
    """Every spelling of *path* an exception text may quote, longest first:
    as given and resolved, each raw, as ``repr`` escapes it (a Windows
    path's backslashes doubled) and with forward slashes."""
    real = os.path.realpath(path)
    forms = {path.as_posix(), Path(real).as_posix()}
    for spelling in (str(path), real):
        forms |= {
            spelling,
            repr(spelling)[1:-1],
            escape_controls(spelling),
            escape_controls(spelling).replace("'", "\\'"),
        }
    return sorted(filter(None, forms), key=len, reverse=True)


def scrub(text: str, path: Path | None, stable_path: str) -> str:
    """*text*, printable on one line (:func:`~pitloom.logging_config.one_line`),
    with the temporary *path* replaced by *stable_path* as a ``FILE=`` value
    is written (escaped, in quotes, when it holds a control character).
    Replaced after *text* is made one line: the stable path keeps its own
    white space, and a control character in it cannot turn the whole text
    into one escaped literal that is no longer the reader's line. A path
    the reader already wrote as a ``FILE=`` value is replaced with its
    quotes, so it is not quoted twice."""
    text = one_line(text)
    if path is None:
        return text
    stable = FIELDS["file"].write(stable_path)
    forms = _path_forms(path)
    # A value the reader wrote as a field (quoted) is replaced whole, and in
    # one pass, so neither it nor the stable path is quoted again.
    spellings = {FIELDS["file"].write(form) for form in forms} | set(forms)
    found = re.compile(
        "|".join(map(re.escape, sorted(spellings, key=len, reverse=True)))
    )
    return found.sub(lambda _: stable, text)


def detail(exc: BaseException, path: Path | None, stable_path: str) -> str:
    """*exc*'s text, see :func:`scrub`; never empty: an exception with no
    message yields its class name."""
    return scrub(str(exc), path, stable_path) or type(exc).__name__


def say_unread(
    log: logging.Logger,
    fmt: AiModelFormat,
    candidate: ModelCandidate,
    exc: Exception,
    path: Path | None,
) -> None:
    """The one warning on *log* for a confirmed model whose read failed: a
    bound the file is over (``model-unreadable``, the closed reason), its
    library missing or failing to import (``library-missing``: an import
    error of a format that needs one, :func:`_say_library`), else the
    reader's own error (``model-unreadable``, the text of :func:`detail`), an
    import error of a reader that needs no library included."""
    where = candidate.physical_path
    requirement = REQUIREMENTS.get(fmt)
    if isinstance(exc, ModelLimitExceeded):
        reason = exc.reason
        emit(log, MODEL_UNREADABLE, _WARNING, format=fmt, file=where, reason=reason)
    elif isinstance(exc, ImportError) and requirement is not None:
        _say_library(log, fmt, candidate, exc, path)
    else:
        error = detail(exc, path, where)
        emit(log, MODEL_UNREADABLE, _WARNING, format=fmt, file=where, error=error)


def _say_library(
    log: logging.Logger,
    fmt: AiModelFormat,
    candidate: ModelCandidate,
    exc: ImportError,
    path: Path | None,
) -> None:
    """``library-missing`` when the module *fmt*'s reader needs is not
    installed, else ``library-unusable`` naming what its import
    reported: the cause of a reader's coded *exc*, or *exc* itself, raised
    by a bare import (the NumPy reader's)."""
    where, spec = candidate.physical_path, REQUIREMENTS[fmt].spec
    if library_missing(fmt, exc):
        emit(log, LIBRARY_MISSING, _WARNING, format=fmt, file=where, requirement=spec)
        return
    cause: BaseException = exc
    if code_of(exc) is not None:
        cause = exc.__cause__ or exc
    error = detail(cause, path, where)
    emit(
        log,
        LIBRARY_UNUSABLE,
        _WARNING,
        format=fmt,
        file=where,
        error=error,
        requirement=spec,
    )


def say_not_a_model(
    log: logging.Logger, refusal: NotAModel, candidate: ModelCandidate
) -> bool:
    """The line on *log* for a file whose header contradicts its model
    suffix (``model-wrong-format``, naming the format the suffix names), or
    is a Git LFS pointer: a whole, valid one is said once for the run (the
    caller's summary), so here only with ``--debug``; an opening whose rest
    does not parse is a defect (``lfs-pointer-malformed``). A pointer named
    ``x.bin`` has no format to name. Returns whether the file is a whole,
    valid pointer."""
    where, fmt = candidate.physical_path, refusal.model_format
    if refusal.reason != LFS_POINTER_REASON:
        emit(log, MODEL_WRONG_FORMAT, _WARNING, format=fmt, file=where)
    elif candidate.pointer is not None and candidate.pointer() is not None:
        key = "" if fmt is None else f"FORMAT={fmt} "
        log.debug(
            "%sFILE=%s: %s; not listed as an AI model",
            key,
            loggable(where),
            refusal.reason,
        )
        return True
    elif fmt is None:
        emit(log, LFS_POINTER_MALFORMED, _WARNING, file=where)
    else:
        emit(log, LFS_POINTER_MALFORMED, _WARNING, format=fmt, file=where)
    return False


def relog_reader_records(
    log: logging.Logger,
    records: Iterable[logging.LogRecord],
    fmt: AiModelFormat,
    candidate: ModelCandidate,
    path: Path,
) -> list[Cap]:
    """Log on *log*, the scanner's, what a reader logged, as its own
    messages: the stable
    ``FORMAT=``/``FILE=`` prefix on a warning (the catalogue's
    :data:`~pitloom.messages.RELAY_FRAME`), the text escaped, the path and
    name of the file the reader was handed replaced by the model's (a
    ``FILE=``/``SOURCE=`` value by its physical path,
    :func:`~pitloom.extract._reader_relay.named_stably`). An over-cap
    warning is said again through the shared helper, naming the model. A
    record's catalogued code is kept, unframed when the frame does not
    allow it (:func:`~pitloom.extract._reader_relay.relay`). Returns the
    limits on one field or part the records say were reached."""
    reached: list[Cap] = []
    dist_name = PurePosixPath(candidate.distribution_path).name
    copied = provenance_source(path.name)
    prefix = RELAY_FRAME.render({"format": fmt, "file": candidate.physical_path})
    for record in records:
        over = over_cap_of(record)
        if over is not None:  # a reader warns over a cap once per read
            cap = field_cap(over[0], fmt)
            warn_over_cap(log, cap, candidate.physical_path, over[1])
            reached.append(cap)
            continue
        cut_at = reached_cap_of(record)
        if cut_at is not None:
            reached.append(cut_at)
        text = named_stably(record.getMessage(), path.name, candidate.physical_path)
        if path.name != dist_name:
            text = text.replace(copied, provenance_source(dist_name))
        relay(log, record, scrub(text, path, candidate.physical_path), prefix)
    return [cap for cap in reached if cap.setting in (None, SETTING_READER_FIELD_LIMIT)]
