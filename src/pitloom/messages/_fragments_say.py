# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Saying the SBOM fragment lines: the error a fragment reader raises
(:class:`FragmentReadError`, by the stage that failed) and the line it is
said in (:func:`warn_fragment_unread`), a fragment that is the document
being built (:func:`warn_same_document`), the values of a ``fragment-missing``
error (:func:`missing_files_text`), a reference to nothing and a run record
or statement a fragment holds that is not well formed.

See also: :mod:`pitloom.messages._fragments` (the entries) and
:mod:`pitloom.messages._fragment_merges_say` (the lines of a merge).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import Final

from pitloom.core.internal_error import InternalError
from pitloom.logging_config import once_path
from pitloom.messages._emit import emit
from pitloom.messages._field_writers import failure_text, file_text
from pitloom.messages._fragments import (
    FRAGMENT_INVALID,
    FRAGMENT_UNREADABLE,
    FRAGMENT_UNUSABLE,
    NOT_JSON_LINE,
    NOT_PARSED_LINE,
    NOT_SPDX_LINE,
    REFERENCE_LINE,
    REFERENCE_NOT_FOUND,
    REQUIRED_NOT_JSON_LINE,
    REQUIRED_NOT_PARSED_LINE,
    REQUIRED_NOT_SPDX_LINE,
    REQUIRED_SAME_DOCUMENT_LINE,
    REQUIRED_UNREADABLE_LINE,
    SAME_DOCUMENT_LINE,
    UNREADABLE_LINE,
)
from pitloom.messages._fragments_provenance import (
    CLAIM_UNREAD_LINE,
    DEFAULTS_UNKNOWN_LINE,
    DEFAULTS_UNKNOWN_MANY_LINE,
    FRAGMENT_INVALID_CLAIM,
    FRAGMENT_INVALID_PROVENANCE,
    FRAGMENT_UNSUPPORTED_DEFAULT,
    FRAGMENT_UNSUPPORTED_SETTING,
    FRAGMENT_UNSUPPORTED_WORD,
    RUN_RECORD_EMPTY_LINE,
    RUN_RECORD_MALFORMED_LINE,
    RUN_RECORD_OUTSIDE_LINE,
    SETTINGS_UNKNOWN_LINE,
    SETTINGS_UNKNOWN_MANY_LINE,
    SHOWN_SETTINGS,
    SOURCE_OUTCOME_INVALID_LINE,
    STATEMENT_KEY_UNKNOWN_LINE,
    WORDS_SUPERSEDED_LINE,
    WORDS_SUPERSEDED_MANY_LINE,
    WORDS_UNKNOWN_LINE,
    WORDS_UNKNOWN_MANY_LINE,
)
from pitloom.messages._reference_type_invalid import (
    REFERENCE_TYPE_INVALID,
    REFERENCE_TYPE_LINE,
)
from pitloom.messages._types import Line, Message

#: The stage of a fragment read: the bytes (``read``), their JSON
#: (``json``), or the SPDX 3 document and its RFC 8785 serialisation
#: (``spdx``).
READ_STAGES: Final = ("read", "json", "spdx")

#: Each stage's entry and its (optional, required) lines; ``limit``: the
#: ``json`` stage, stopped by a limit of the parser.
_STAGE_LINES: Final[Mapping[str, tuple[Message, Line, Line]]] = MappingProxyType(
    {
        "read": (FRAGMENT_UNREADABLE, UNREADABLE_LINE, REQUIRED_UNREADABLE_LINE),
        "json": (FRAGMENT_INVALID, NOT_JSON_LINE, REQUIRED_NOT_JSON_LINE),
        "limit": (FRAGMENT_INVALID, NOT_PARSED_LINE, REQUIRED_NOT_PARSED_LINE),
        "spdx": (FRAGMENT_INVALID, NOT_SPDX_LINE, REQUIRED_NOT_SPDX_LINE),
    }
)

#: The most fragment paths a ``fragment-missing`` line names before ``and
#: N more``.
SHOWN_FILES: Final = 10


class FragmentReadError(Exception):
    """A fragment that could not be read into an object set, at *stage*
    (one of :data:`READ_STAGES`), because of *cause*; *limit*: a limit of the
    JSON parser, which says nothing of the JSON. Its text is *cause*'s
    as a ``failure`` field writes it (masked, on one line, cut), never the
    raw text: a fragment's keys and values are attacker text.

    Raises:
        pitloom.core.internal_error.InternalError: *stage* is not one of
            :data:`READ_STAGES`.
    """

    def __init__(
        self, stage: str, cause: BaseException, *, limit: bool = False
    ) -> None:
        if stage not in READ_STAGES:
            raise InternalError(f"fragment read stage {stage!r} is not one")
        super().__init__(stage, cause)
        #: Where the read failed.
        self.stage: str = stage
        #: What failed.
        self.cause: BaseException = cause
        #: Whether a limit of the JSON parser stopped it.
        self.limit: bool = limit

    def __str__(self) -> str:
        return failure_text(self.cause)


def warn_fragment_unread(
    log: logging.Logger,
    file: str | os.PathLike[str],
    exc: FragmentReadError,
    *,
    required: bool,
) -> None:
    """The one ``WARNING:`` on *log* for the fragment *file* (as configured,
    or a ``loom merge`` directory joined with its name) that *exc* says
    could not be read: ``fragment-unreadable`` for the ``read`` stage,
    ``fragment-invalid`` for ``json`` and ``spdx``; not merged, or,
    *required*, the merge will fail."""
    entry, optional, needed = _STAGE_LINES["limit" if exc.limit else exc.stage]
    line = needed if required else optional
    emit(log, entry, logging.WARNING, line=line, file=file, failure=exc.cause)


def warn_same_document(
    log: logging.Logger,
    file: str | os.PathLike[str],
    spdx_id: str,
    *,
    required: bool,
) -> None:
    """The one ``WARNING:`` on *log* for the fragment *file* whose
    ``SpdxDocument`` *spdx_id* is the document being merged into
    (``fragment-unusable``)."""
    line = REQUIRED_SAME_DOCUMENT_LINE if required else SAME_DOCUMENT_LINE
    emit(log, FRAGMENT_UNUSABLE, logging.WARNING, line=line, file=file, spdx_id=spdx_id)


def missing_files_text(files: Sequence[str | os.PathLike[str]]) -> str:
    """*files* (the required fragments not merged, as configured, in
    configuration order) as the ``files`` field of ``fragment-missing``:
    each written as a ``FILE=`` value is (masked, escaped), comma-separated,
    at most :data:`SHOWN_FILES`, then ``and N more``.

    Raises:
        pitloom.core.internal_error.InternalError: *files* is empty.
    """
    if not files:
        raise InternalError("fragment-missing names no fragment")
    shown = ", ".join(file_text(f) for f in files[:SHOWN_FILES])
    more = len(files) - SHOWN_FILES
    return f"{shown} and {more} more" if more > 0 else shown


def warn_reference_not_found(
    log: logging.Logger, *, spdx_id: str, prop: str, reference: str
) -> None:
    """The one ``WARNING:`` on *log* for the element *spdx_id* whose
    property *prop* names *reference*, which the merged document does not
    hold (``reference-not-found``). An empty *reference* (a fragment's
    empty IRI) is shown as ``-``."""
    emit(
        log,
        REFERENCE_NOT_FOUND,
        logging.WARNING,
        line=REFERENCE_LINE,
        spdx_id=spdx_id,
        property=prop,
        reference=reference or "-",
    )


def warn_reference_type(
    log: logging.Logger,
    *,
    spdx_id: str,
    prop: str,
    reference: str,
    actual: str,
    expected: str,
) -> None:
    """The one ``WARNING:`` on *log* for the element *spdx_id* whose property
    *prop* names *reference*, which is of the type *actual*, not
    *expected*."""
    emit(
        log,
        REFERENCE_TYPE_INVALID,
        logging.WARNING,
        line=REFERENCE_TYPE_LINE,
        spdx_id=spdx_id,
        property=prop,
        reference=reference,
        actual_type=actual,
        reference_type=expected,
    )


def warn_run_record(
    log: logging.Logger,
    file: str,
    spdx_id: str,
    *,
    outside: int | None = None,
    unreached: int | None = None,
) -> None:
    """The ``WARNING:`` for the run record *spdx_id* of the fragment
    *file*: malformed (neither count given), naming *outside* elements not
    of its fragment, or reaching none of its *unreached* hashed elements."""
    number = outside if outside is not None else unreached
    if number is None:
        emit(
            log,
            FRAGMENT_INVALID_PROVENANCE,
            logging.WARNING,
            line=RUN_RECORD_MALFORMED_LINE,
            file=file,
            spdx_id=spdx_id,
        )
        return
    emit(
        log,
        FRAGMENT_INVALID_PROVENANCE,
        logging.WARNING,
        line=RUN_RECORD_OUTSIDE_LINE if outside is not None else RUN_RECORD_EMPTY_LINE,
        file=file,
        spdx_id=spdx_id,
        number=number,
    )


def warn_claim_unread(
    log: logging.Logger,
    file: str | os.PathLike[str],
    spdx_id: str,
    problem: str,
    number: int,
) -> None:
    """The one ``WARNING:`` on *log* for the file *file* with *number*
    claim strings that do not read, the first on the element *spdx_id* for
    *problem* (``fragment-invalid/claim-string``)."""
    emit(
        log,
        FRAGMENT_INVALID_CLAIM,
        logging.WARNING,
        line=CLAIM_UNREAD_LINE,
        file=file,
        spdx_id=spdx_id,
        error=problem,
        number=number,
    )


def say_settings_unknown(
    log: logging.Logger, file: str, spdx_id: str, settings: tuple[str, ...]
) -> None:
    """The one ``INFO:`` for the run record *spdx_id* of the fragment *file*
    that holds *settings* this version does not know, sorted, kept as written
    (``fragment-unsupported/setting``): how many, and the first
    :data:`SHOWN_SETTINGS` by name."""
    many = len(settings) > SHOWN_SETTINGS
    emit(
        log,
        FRAGMENT_UNSUPPORTED_SETTING,
        logging.INFO,
        line=SETTINGS_UNKNOWN_MANY_LINE if many else SETTINGS_UNKNOWN_LINE,
        file=file,
        spdx_id=spdx_id,
        number=len(settings),
        entries=settings[:SHOWN_SETTINGS],
    )


def say_defaults_unknown(
    log: logging.Logger, file: str, spdx_id: str, fields: tuple[str, ...]
) -> None:
    """The one ``INFO:`` for the fragment *file* whose run records hold
    defaults for *fields* this version does not know, sorted, left out of the
    merged record, the first on the record *spdx_id*
    (``fragment-unsupported/default``): how many, and the first
    :data:`SHOWN_SETTINGS` by name."""
    many = len(fields) > SHOWN_SETTINGS
    emit(
        log,
        FRAGMENT_UNSUPPORTED_DEFAULT,
        logging.INFO,
        line=DEFAULTS_UNKNOWN_MANY_LINE if many else DEFAULTS_UNKNOWN_LINE,
        file=file,
        spdx_id=spdx_id,
        number=len(fields),
        entries=fields[:SHOWN_SETTINGS],
    )


def say_words_unknown(
    log: logging.Logger, path: Path, file: str, spdx_id: str, words: tuple[str, ...]
) -> None:
    """The one ``INFO:`` for the fragment *path* (*file* in a line) whose provenance, as
    merged, holds *words* (``<key>=<word>``, sorted) this version does not
    know, the first on the element *spdx_id* (``fragment-unsupported/word``):
    how many, and the first :data:`SHOWN_SETTINGS` of them."""
    many = len(words) > SHOWN_SETTINGS
    emit(
        log,
        FRAGMENT_UNSUPPORTED_WORD,
        logging.INFO,
        line=WORDS_UNKNOWN_MANY_LINE if many else WORDS_UNKNOWN_LINE,
        once=f"words-unknown|{once_path(path)}|{words}",
        file=file,
        spdx_id=spdx_id,
        number=len(words),
        entries=words[:SHOWN_SETTINGS],
    )


def say_words_superseded(
    log: logging.Logger, path: Path, file: str, spdx_id: str, words: tuple[str, ...]
) -> None:
    """As :func:`say_words_unknown`, for *words* the merged document no longer
    holds: the merge superseded the provenance that held them."""
    many = len(words) > SHOWN_SETTINGS
    emit(
        log,
        FRAGMENT_UNSUPPORTED_WORD,
        logging.INFO,
        line=WORDS_SUPERSEDED_MANY_LINE if many else WORDS_SUPERSEDED_LINE,
        once=f"words-superseded|{once_path(path)}|{words}",
        file=file,
        spdx_id=spdx_id,
        number=len(words),
        entries=words[:SHOWN_SETTINGS],
    )


def warn_statement_key_unknown(log: logging.Logger, file: str, spdx_id: str) -> None:
    """The ``WARNING:`` for the ``fields`` statement of the Annotation
    *spdx_id* of the fragment *file* holding a key its schema has not."""
    emit(
        log,
        FRAGMENT_INVALID_PROVENANCE,
        logging.WARNING,
        line=STATEMENT_KEY_UNKNOWN_LINE,
        file=file,
        spdx_id=spdx_id,
    )


def warn_source_outcome_dropped(
    log: logging.Logger, file: str, spdx_id: str, number: int
) -> None:
    """The one ``WARNING:`` for the fragment *file* whose *number*
    ``fields`` statements held a malformed list of source outcomes, naming
    the first of them, the Annotation *spdx_id*."""
    emit(
        log,
        FRAGMENT_INVALID_PROVENANCE,
        logging.WARNING,
        line=SOURCE_OUTCOME_INVALID_LINE,
        file=file,
        spdx_id=spdx_id,
        number=number,
    )
