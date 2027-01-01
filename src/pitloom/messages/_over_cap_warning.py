# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one ``WARNING:`` for an input over a cap (:func:`warn_over_cap`),
the one for a model's metadata over its annotation budget
(:func:`warn_metadata_budget`), and reading a cap back off a record
(:func:`over_cap_of`).

See also: :mod:`pitloom.messages._over_cap` (the ``over-cap`` entry and
:class:`~pitloom.messages.files.Cap`).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from pitloom.core.internal_error import InternalError
from pitloom.logging_config import once_path
from pitloom.messages._emit import emit
from pitloom.messages._field_tables import NO_LICENCE
from pitloom.messages._over_cap import (
    BUDGET_NO_FIT_LINE,
    BUDGET_NO_KEY_LINE,
    COMPANION_NOT_READ,
    COMPARISON_LINE,
    FILE_BUDGET_NO_FIT_LINE,
    FILE_BUDGET_NO_KEY_LINE,
    KEY_LINE,
    METADATA_NOT_READ,
    MODEL_LINE,
    OVER_CAP,
    OVER_CAP_DATASET_HASH_SIZE,
    OVER_CAP_MODEL_EXTRACT_SIZE,
    OVER_CAP_READER_FIELD_LIMIT,
    OVER_CAP_READER_MODEL_LIMIT,
    OVER_CAP_SIZE_NUMBER_LIMIT,
    PACKAGE_COMPARISON_LINE,
    PACKAGE_KEY_LINE,
    READER_SETTINGS,
    Cap,
)
from pitloom.messages._types import Line, Message

#: The variant a cap set by a setting of the run record is said by
#: (:attr:`~pitloom.messages.files.Cap.setting`).
_VARIANTS: dict[str, Message] = {
    "dataset_hash_size": OVER_CAP_DATASET_HASH_SIZE,
    "model_extract_size": OVER_CAP_MODEL_EXTRACT_SIZE,
    "size_number_limit": OVER_CAP_SIZE_NUMBER_LIMIT,
}

#: The variant a fixed limit of a model reader is said by.
_READER_VARIANTS: dict[str, Message] = {
    "reader_field_limit": OVER_CAP_READER_FIELD_LIMIT,
    "reader_model_limit": OVER_CAP_READER_MODEL_LIMIT,
}

#: The LogRecord attribute holding the (cap, outcome) of an over-cap warning.
_OVER_CAP_ATTR = "pitloom_over_cap"
_REACHED_ATTR = "pitloom_reached_cap"


def _reader_line(
    cap: Cap, line: Line, values: dict[str, object]
) -> tuple[Message, Line]:
    """The variant of a model reader's *cap* and its line, *values* made
    the line's: the cap's name as ``reader_cap``. A limit on a whole file
    says what was done itself, for a model or a file beside one.

    Raises:
        pitloom.core.internal_error.InternalError: A field's cap names no
            model, or a limit on a whole file names neither a model nor a
            file, or is given another outcome.
    """
    message = _READER_VARIANTS[str(cap.setting)]
    values["reader_cap"] = values.pop("purpose")
    if message is not OVER_CAP_READER_MODEL_LIMIT:
        if line is MODEL_LINE:
            return message, message.lines[0]
    else:
        of_model, of_companion = message.lines
        # The outcome is written out in each of the variant's lines.
        outcome = values.pop("outcome")
        if line is MODEL_LINE and outcome == METADATA_NOT_READ:
            return message, of_model
        if line is KEY_LINE and cap.subject == "FILE" and outcome == COMPANION_NOT_READ:
            values["file"] = values.pop("name")
            del values["key"]
            return message, of_companion
    raise InternalError(f"the cap of {cap.setting!r} is said in another line")


def _cap_line(
    cap: Cap, where: str, package: str | None
) -> tuple[Line, dict[str, object]]:
    """The line naming the input *where* over *cap*, and its subject's
    values: after the model's format, after *package* and the key, or after
    the key.

    Raises:
        pitloom.core.internal_error.InternalError: A model's cap names a
            package.
    """
    if cap.model_format is not None:
        if package is not None:
            raise InternalError("a model's cap names no package")
        return MODEL_LINE, {"format": cap.model_format, "file": where}
    if package is not None:
        return PACKAGE_KEY_LINE, {"package": package, "key": cap.subject, "name": where}
    return KEY_LINE, {"key": cap.subject, "name": where}


def licence_cap_outcome(is_open: bool) -> str:
    """What the line of a licence file over the size cap says was done; *is_open*:
    with what it does to the licence of the package whose SBOM is made."""
    return f"not read, {NO_LICENCE}" if is_open else "skipped"


# One value per part of the line, then how often it is said.
# pylint: disable-next=too-many-arguments
def warn_over_cap(
    log: logging.Logger,
    cap: Cap,
    where: str,
    outcome: str = "skipped",
    *,
    once: bool = False,
    key: str | None = None,
    package: str | None = None,
) -> None:
    """The one ``WARNING:`` for an input over *cap*, ``[over-cap]`` (the
    variant of its setting, :attr:`Cap.setting`; a model reader's cap in
    the family's own words, purpose and unit kept):
    *where* names the input (escaped), after its key, after *package* and
    its key (a dependency's input; never a model's), or after the model's
    format (:attr:`Cap.model_format`); *outcome* says what was read and
    what was not. *once*: once per cap and input in this process (a repeat
    is ``DEBUG``), the input known by *key* (default *package* and
    *where*, a path made absolute) when two spellings name one input. The
    record carries *cap* and *outcome* for :func:`over_cap_of`.

    Raises:
        pitloom.core.internal_error.InternalError: *package* is given for a
            model's cap.
    """
    line, values = _cap_line(cap, where, package)
    values.update(cap.reason_values(), outcome=outcome)
    message = OVER_CAP
    if cap.setting in READER_SETTINGS:
        message, line = _reader_line(cap, line, values)
    elif cap.setting is not None:
        message = _VARIANTS[cap.setting]
        (variant,) = message.lines
        shape = variant.template.replace("%(cap_name)s", "%(purpose)s")
        if shape.replace(f"-{cap.unit} ", "-%(unit)s ") != line.template:
            raise InternalError(f"the cap of {cap.setting!r} is said in another line")
        line = variant
        values["cap_name"] = values.pop("purpose")
        del values["unit"]  # written out in the variant's line
    if key is None:
        key = once_path(where) if package is None else f"{package}\n{where}"
    seen = f"over-cap:{cap.purpose}:{key}" if once else None
    emit(
        log,
        message,
        logging.WARNING,
        line=line,
        once=seen,
        extra={_OVER_CAP_ATTR: (cap, outcome)},
        frame=None,
        frame_values=None,
        **values,
    )


def warn_over_comparison(
    log: logging.Logger, cap: Cap, file: str, licence: str, *, package: str | None
) -> None:
    """The ``WARNING:`` (``[over-cap]``) that the texts of the licence *file*,
    of the dependency *package* if any, were not compared with that of *licence*,
    as it would take more characters than *cap* has."""
    named: dict[str, Any] = {"file": file, "expression": licence, **cap.reason_values()}
    line = COMPARISON_LINE
    if package is not None:
        line = PACKAGE_COMPARISON_LINE
        named["package"] = package
    once = f"over-cap:{cap.purpose}:{package}\n{once_path(file)}"
    emit(log, OVER_CAP, logging.WARNING, line=line, once=once, **named)


def warn_metadata_budget(
    log: logging.Logger, cap: Cap, where: str, keys: int | None
) -> None:
    """The one ``WARNING:`` (``[over-cap]``) that the metadata of the model
    *where* does not fit its annotation budget *cap*: even with no key, so
    the annotation is left out (*keys* ``None``), or only with all its
    *keys* left out. Named after the model's format, or by its file alone
    when the cap names none (:meth:`Cap.of_model`).

    Raises:
        pitloom.core.internal_error.InternalError: *keys* is not a count of
            one or more, or *cap* does not count bytes.
    """
    if keys is not None and (isinstance(keys, bool) or keys < 1):
        raise InternalError(f"not a count of metadata keys left out: {keys!r}")
    if cap.unit != "byte":
        raise InternalError(f"a metadata budget counts bytes, not {cap.unit!r}")
    # Each value is a field's, written by it: emit takes them as keywords.
    values: dict[str, Any] = {
        "file": where,
        "limit": cap.limit,
        "purpose": cap.purpose,
    }
    if cap.model_format is not None:
        values["format"] = cap.model_format
        line = BUDGET_NO_FIT_LINE if keys is None else BUDGET_NO_KEY_LINE
    else:
        line = FILE_BUDGET_NO_FIT_LINE if keys is None else FILE_BUDGET_NO_KEY_LINE
    if keys is not None:
        values["number"] = keys
    emit(log, OVER_CAP, logging.WARNING, line=line, **values)


def warn_archive_member_over_cap(
    log: logging.Logger,
    cap: Cap,
    archive: str | Path,
    member: str,
    outcome: str = "skipped",
) -> None:
    """:func:`warn_over_cap` for one *member* of *archive*, ``once``: named
    ``<archive file name>:<member>``, never the archive's directory (a
    built or temporary archive sits in one of this machine's), the warning
    kept once per path and member, so two archives of one name are each
    said."""
    warn_over_cap(
        log,
        cap,
        f"{Path(archive).name}:{member}",
        outcome,
        once=True,
        key=f"{archive}:{member}",
    )


def reached_cap(cap: Cap) -> dict[str, object]:
    """The ``extra`` of a line of another family that says an input was cut
    at *cap* (a ``model-field-unreadable`` line that names the cut), for
    :func:`reached_cap_of`."""
    return {_REACHED_ATTR: cap}


def reached_cap_of(record: logging.LogRecord) -> Cap | None:
    """The cap a record of another family says it cut at
    (:func:`reached_cap`); else ``None``."""
    found: Cap | None = getattr(record, _REACHED_ATTR, None)
    return found


def over_cap_of(record: logging.LogRecord) -> tuple[Cap, str] | None:
    """The cap and outcome of a record :func:`warn_over_cap` logged, so a
    caller relaying it can name the input in its own words; else ``None``."""
    found: tuple[Cap, str] | None = getattr(record, _OVER_CAP_ATTR, None)
    return found
