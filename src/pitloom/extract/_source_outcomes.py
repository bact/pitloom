# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcome of a model file whose read reached a limit or
failed: ``refused`` (a limit on the whole model), ``partial`` (a limit on
one field or part), ``failed`` (a broken file, an unknown version, a
library that does not answer).

See also: :mod:`pitloom.extract._format_only` (the record and the stub),
:mod:`pitloom.extract.scanner` (the caller) and
:mod:`pitloom.extract.ai_model.limits` (what a reader raises).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import TYPE_CHECKING

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.claim import (
    NOT_MEASURED,
    OUTCOME_FAILED,
    OUTCOME_PARTIAL,
    REASON_FILE_UNREADABLE,
    REASON_TOOL_INCOMPATIBLE,
    REASON_TOOL_MISSING,
    ClaimText,
    parse_claim_string,
)
from pitloom.core.claim.outcome_names import (
    REASON_FORMAT_UNSUPPORTED,
    REASON_SOURCE_MALFORMED,
    REASON_WEIGHTS_UNDECODED,
)
from pitloom.core.model_parameters import PARAMETER_COUNT_PROVENANCE_KEY
from pitloom.core.optional_libraries import not_installed
from pitloom.core.run_settings import READER_LIMIT_SETTINGS, setting_reason
from pitloom.extract._format_only import candidate_outcome, format_only
from pitloom.extract.ai_model.formats import UnsupportedVersion
from pitloom.extract.ai_model.limits import ModelLimitExceeded
from pitloom.extract.ai_model.reader_requirements import REQUIREMENTS
from pitloom.messages import code_of
from pitloom.messages.files import Cap
from pitloom.messages.libraries import LIBRARY_MISSING

if TYPE_CHECKING:
    from pitloom.extract.scan_candidates import ModelCandidate

__all__ = [
    "failed",
    "failure_of",
    "library_missing",
    "reason_of_failure",
    "record_partial",
    "record_uncounted",
    "refused",
]

#: The reasons a reader gives a parameter count it did not make because
#: one part of the file is in a form it does not count: the file's outcome
#: is then ``partial`` for the same reason.
_UNCOUNTED_REASONS = frozenset({REASON_FORMAT_UNSUPPORTED, REASON_WEIGHTS_UNDECODED})


def refused(fmt: AiModelFormat, candidate: ModelCandidate, cap: Cap) -> AiModelMetadata:
    """The format-only entry of a model over *cap*, a limit on the whole
    model under a setting of the run record: ``refused``, the reason
    ``over-`` and the setting's name; a reader's fixed limit, whose setting
    of the run record says only ``fixed``, with the cap's
    :attr:`~pitloom.messages.files.Cap.note` (a setting that holds its
    value needs none)."""
    setting = str(cap.setting)
    note = cap.note if setting in READER_LIMIT_SETTINGS else None
    return format_only(fmt, candidate, setting_reason(setting), note=note)


def record_partial(
    meta: AiModelMetadata, candidate: ModelCandidate, caps: Iterable[Cap]
) -> None:
    """Record on *meta*, read from *candidate*'s file, that the read left
    out or cut what was over *caps*, the limits on one field or part
    reached, in the order reached: one outcome ``partial`` for the file,
    each limit once in its ``Note``; none without a limit."""
    notes = list(dict.fromkeys(cap.note for cap in caps))
    if not notes:
        return
    reason = setting_reason("reader_field_limit")
    outcome = candidate_outcome(candidate, OUTCOME_PARTIAL, reason, "; ".join(notes))
    meta.source_outcome.append(outcome)


def record_uncounted(meta: AiModelMetadata, candidate: ModelCandidate) -> None:
    """Record on *meta*, read from *candidate*'s file, the outcome
    ``partial`` its reader's parameter count claim implies: a count
    ``not-measured`` because the weights are compressed
    (``weights-undecoded``) or of a part Pitloom has no rule to count
    (``format-unsupported``), with the claim's ``Note``. The claim is the
    one record of it, so every reader that writes one gets the outcome."""
    entry = meta.provenance.get(PARAMETER_COUNT_PROVENANCE_KEY)
    if not isinstance(entry, ClaimText):
        return
    claim = parse_claim_string(entry, field=PARAMETER_COUNT_PROVENANCE_KEY).claim
    if claim.basis != NOT_MEASURED or claim.reason not in _UNCOUNTED_REASONS:
        return
    outcome = candidate_outcome(candidate, OUTCOME_PARTIAL, claim.reason, claim.note)
    meta.source_outcome.append(outcome)


def library_missing(fmt: AiModelFormat, exc: ImportError) -> bool:
    """Whether *exc*, raised reading a model of *fmt*, a format that needs
    a library, says the library is not installed (else: installed and
    failing to import): by a reader's coded error, or by the bare import
    error itself (the NumPy reader's)."""
    code = code_of(exc)
    if code is None:
        return not_installed(REQUIREMENTS[fmt], exc)
    return code == LIBRARY_MISSING.code


def _causes(exc: BaseException) -> Iterator[BaseException]:
    """*exc*, then each error it was raised ``from`` (``__cause__``), each
    once: a cycle ends the walk."""
    seen: set[int] = set()
    cause: BaseException | None = exc
    while cause is not None and id(cause) not in seen:
        yield cause
        seen.add(id(cause))
        cause = cause.__cause__


def _system_error(exc: BaseException) -> bool:
    """Whether *exc* or an error it was raised from is an error of the
    operating system: an :class:`OSError` with an ``errno`` (a permission
    or I/O error). A reader re-raises one as a ``ValueError`` from it. An
    ``OSError`` with no ``errno`` is a library's word for content it cannot
    read (``h5py`` raises one for a truncated file or a bad signature, and
    a ``PermissionError`` with ``errno`` 13 for a file it may not open), so
    it is no system error; nor is an ``EOFError``, a ``struct.error``, a
    ``zipfile.BadZipFile`` or a ``json.JSONDecodeError`` (no ``OSError``)."""
    return any(
        isinstance(cause, OSError) and cause.errno is not None for cause in _causes(exc)
    )


def _unsupported(exc: BaseException) -> bool:
    """Whether *exc* or an error it was raised from is a reader's
    :class:`~pitloom.extract.ai_model.formats.UnsupportedVersion`."""
    return any(isinstance(cause, UnsupportedVersion) for cause in _causes(exc))


def reason_of_failure(exc: BaseException) -> str:
    """The reason of the source outcome ``failed`` for the read of a file
    that raised *exc*: an error of the operating system in it or in the
    errors it was raised from (``file-unreadable``, :func:`_system_error`);
    a version the reader does not know (``format-unsupported``); else a
    broken file (``source-malformed``)."""
    if _system_error(exc):
        return REASON_FILE_UNREADABLE
    if _unsupported(exc):
        return REASON_FORMAT_UNSUPPORTED
    return REASON_SOURCE_MALFORMED


def failure_of(exc: Exception, fmt: AiModelFormat) -> tuple[str, str | None] | None:
    """The reason and ``Note`` of the source outcome ``failed`` for a read
    of a model of *fmt* that raised *exc*, the first of: what the raise
    site of a :class:`~pitloom.extract.ai_model.limits.ModelLimitExceeded`
    names (``None``: it records no outcome); the library missing
    (``tool-missing``) or failing to import (``tool-incompatible``, the
    module named); else :func:`reason_of_failure`."""
    if isinstance(exc, ModelLimitExceeded):
        return None if exc.fault is None else (exc.fault, exc.tool)
    requirement = REQUIREMENTS.get(fmt)
    if isinstance(exc, ImportError) and requirement is not None:
        if library_missing(fmt, exc):
            return REASON_TOOL_MISSING, None
        return REASON_TOOL_INCOMPATIBLE, requirement.module
    return reason_of_failure(exc), None


def failed(
    fmt: AiModelFormat, candidate: ModelCandidate, exc: Exception
) -> AiModelMetadata:
    """The format-only entry of a model whose read raised *exc*, with its
    source outcome ``failed`` (:func:`failure_of`)."""
    failure = failure_of(exc, fmt)
    if failure is None:
        return format_only(fmt, candidate)
    reason, note = failure
    return format_only(fmt, candidate, reason, outcome=OUTCOME_FAILED, note=note)
