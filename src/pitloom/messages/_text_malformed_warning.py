# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one ``WARNING:`` for text holding lone surrogates
(:func:`warn_lone_surrogates`; a licence value:
:func:`warn_license_surrogates`), and the lines for a name the ID registry
cannot hold (:func:`registry_name_error`, :func:`warn_registry_name_skipped`,
:func:`warn_registry_file_name`).

See also: :mod:`pitloom.messages._text_malformed` (the entry).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Sequence
from typing import Any

from pitloom.core.internal_error import InternalError
from pitloom.logging_config import once_path
from pitloom.messages._emit import CodedValueError, emit
from pitloom.messages._text_malformed import (
    ELEMENT_LINE,
    FILE_LINE,
    IDENTITY_FILE_LINE,
    IDENTITY_PACKAGE_LINE,
    LICENSE_LINE,
    METADATA_FILE_LINE,
    METADATA_FILE_UNSTATED_LINE,
    METADATA_PACKAGE_LINE,
    METADATA_PACKAGE_UNSTATED_LINE,
    MODEL_LINE,
    NO_HEADERS_FILE_LINE,
    NO_HEADERS_PACKAGE_LINE,
    RECORD_LINE,
    REGISTRY_FILE_NAME_LINE,
    REGISTRY_NAME_LINE,
    REGISTRY_NAME_SKIPPED_LINE,
    RUN_LINE,
    SAME_SPELLING_LINE,
    TEXT_MALFORMED,
    TEXT_MALFORMED_NO_HEADERS,
    TEXT_MALFORMED_NOT_UTF8,
    TEXT_MALFORMED_RECORD,
    TEXT_MALFORMED_REGISTRY,
)


def warn_lone_surrogates(
    log: logging.Logger,
    *,
    file: str | os.PathLike[str],
    model_format: str | None = None,
    once: bool = False,
) -> None:
    """The one ``WARNING:`` on *log* that text read from *file* (as the
    line names it, raw: the line escapes it) held lone surrogates, now
    written as text, ``[text-malformed]``; *model_format* names the format
    of a model file first. Each caller says it once per file; *once*, for a
    file one run reads several times (a card of several models): once per
    *file* in this process (a repeat is ``DEBUG``)."""
    if model_format is None:
        emit(
            log,
            TEXT_MALFORMED,
            logging.WARNING,
            line=FILE_LINE,
            once=f"text-malformed:{once_path(file)}" if once else None,
            file=file,
        )
    else:
        emit(
            log,
            TEXT_MALFORMED,
            logging.WARNING,
            line=MODEL_LINE,
            file=file,
            format=model_format,
        )


def warn_run_surrogates(log: logging.Logger, *, run: str) -> None:
    """The one ``WARNING:`` on *log* that the report of the Model Provenance
    Kit's *run* (raw: the line escapes it) held lone surrogates, now written
    as text, ``[text-malformed]``; said once per run."""
    emit(log, TEXT_MALFORMED, logging.WARNING, line=RUN_LINE, run=run)


def warn_element_surrogates(log: logging.Logger, *, spdx_id: str) -> None:
    """The one ``WARNING:`` on *log* that an SBOM element other than a file,
    *spdx_id* (as held, raw: the line escapes it), held lone surrogates, now
    written as text, ``[text-malformed]``; said once per SBOM."""
    emit(log, TEXT_MALFORMED, logging.WARNING, line=ELEMENT_LINE, spdx_id=spdx_id)


def warn_same_spelling(log: logging.Logger, *, file: str, spdx_id: str) -> None:
    """The one ``WARNING:`` on *log* that *file*, a name written as text for
    its lone surrogates, is also the name of another element of the SBOM,
    *spdx_id* one of the two, ``[text-malformed]``; said once per SBOM."""
    emit(
        log,
        TEXT_MALFORMED,
        logging.WARNING,
        line=SAME_SPELLING_LINE,
        file=file,
        spdx_id=spdx_id,
    )


def warn_license_surrogates(log: logging.Logger, *, value: str, once: str) -> None:
    """The one ``WARNING:`` on *log* that the licence *value* (as read, raw:
    the line escapes it) held lone surrogates, each replaced with U+FFFD,
    ``[text-malformed]``; said once per *once* key and process."""
    emit(
        log,
        TEXT_MALFORMED,
        logging.WARNING,
        line=LICENSE_LINE,
        once=once,
        license=value,
    )


def _subject(
    file: str | os.PathLike[str] | None, package: str | None
) -> dict[str, Any]:
    """The one that is given: the Core Metadata *file*, or the installed
    *package* it is of."""
    if (file is None) is (package is None):
        raise InternalError("Core Metadata is of a file or of a package")
    return {"file": file} if package is None else {"package": package}


def warn_metadata_not_utf8(
    log: logging.Logger,
    *,
    file: str | os.PathLike[str] | None = None,
    package: str | None = None,
    unstated: Sequence[str] = (),
) -> None:
    """The one ``WARNING:`` on *log* that the Core Metadata *file* (as the
    line names it), or that of the installed *package*, is not UTF-8,
    ``[text-malformed/not-utf8]``; *unstated*: which of ``name`` and
    ``version`` did not decode. Each caller says it once per file.

    Raises:
        pitloom.core.internal_error.InternalError: Not one of *file* and
            *package* is given.
    """
    values = _subject(file, package)
    if unstated:
        values["identity"] = " and ".join(unstated)
        lines = (METADATA_FILE_UNSTATED_LINE, METADATA_PACKAGE_UNSTATED_LINE)
    else:
        lines = (METADATA_FILE_LINE, METADATA_PACKAGE_LINE)
    line = lines[0 if package is None else 1]
    emit(log, TEXT_MALFORMED_NOT_UTF8, logging.WARNING, line=line, **values)


def warn_identity_replaced(
    log: logging.Logger,
    unstated: Sequence[str],
    *,
    file: str | os.PathLike[str] | None = None,
    package: str | None = None,
) -> None:
    """The one ``WARNING:`` on *log* that *unstated* (``name``, ``version``)
    of the Core Metadata *file*, or that of the installed *package*, holds
    U+FFFD in a file that is UTF-8, ``[text-malformed/not-utf8]``.

    Raises:
        pitloom.core.internal_error.InternalError: Not one of *file* and
            *package* is given.
    """
    line = IDENTITY_FILE_LINE if package is None else IDENTITY_PACKAGE_LINE
    values = _subject(file, package)
    values["identity"] = " and ".join(unstated)
    emit(log, TEXT_MALFORMED_NOT_UTF8, logging.WARNING, line=line, **values)


def warn_metadata_no_headers(
    log: logging.Logger,
    *,
    file: str | os.PathLike[str] | None = None,
    package: str | None = None,
) -> None:
    """The one ``WARNING:`` on *log* that no header can be read in the Core
    Metadata *file*, or that of the installed *package*,
    ``[text-malformed/no-headers]``.

    Raises:
        pitloom.core.internal_error.InternalError: Not one of *file* and
            *package* is given.
    """
    line = NO_HEADERS_FILE_LINE if package is None else NO_HEADERS_PACKAGE_LINE
    values = _subject(file, package)
    emit(log, TEXT_MALFORMED_NO_HEADERS, logging.WARNING, line=line, **values)


def warn_record_partial(log: logging.Logger, *, package: str) -> None:
    """The one ``WARNING:`` on *log* that the ``RECORD`` of the installed
    *package* could not be read in full, ``[text-malformed/record]``."""
    emit(
        log,
        TEXT_MALFORMED_RECORD,
        logging.WARNING,
        line=RECORD_LINE,
        package=package,
    )


def registry_name_error(part: str, text: str) -> CodedValueError:
    """The error to raise for *text*, the *part* (one of
    :data:`~pitloom.messages._field_tables.REGISTRY_PARTS`) of an element the
    ID registry is asked to hold, which holds lone surrogates its UTF-8 file
    cannot hold, ``text-malformed/registry``; the line shows it escaped."""
    return CodedValueError(
        TEXT_MALFORMED_REGISTRY,
        line=REGISTRY_NAME_LINE,
        registry_part=part,
        value=text,
    )


def warn_registry_name_skipped(
    log: logging.Logger, part: str, text: str, *, once: str | None = None
) -> None:
    """The one ``WARNING:`` on *log* for an SBOM element the ID registry
    leaves out, as :func:`registry_name_error` words its *part* and *text*.
    *once*: said once per key and process (a repeat is ``DEBUG``)."""
    emit(
        log,
        TEXT_MALFORMED_REGISTRY,
        logging.WARNING,
        line=REGISTRY_NAME_SKIPPED_LINE,
        once=once,
        registry_part=part,
        value=text,
    )


def warn_registry_file_name(
    log: logging.Logger, *, path: str | os.PathLike[str]
) -> None:
    """The one ``WARNING:`` on *log* for a file ``loom id generate`` leaves
    out of the index because the ID registry cannot hold its name (*path*,
    as the line names it, raw: the line quotes and escapes it). After ``ID
    registry: `` the subject ``FILE=`` is the registry file only."""
    emit(
        log,
        TEXT_MALFORMED_REGISTRY,
        logging.WARNING,
        line=REGISTRY_FILE_NAME_LINE,
        path=path,
    )
