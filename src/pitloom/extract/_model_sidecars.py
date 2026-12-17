# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Hugging Face files beside a local model: where they are
(:class:`SidecarFolder`), the bounded read of each (:func:`read_sidecar`)
and one scan's memory of what each gave (:class:`SidecarCache`).

A sidecar is a file in the model file's own directory (for a model
directory, in its parent): never one of a parent or of a subdirectory,
which commonly holds another export (``onnx/``). Four are read as JSON
(:data:`PARSED_FILES`): ``config.json``, ``generation_config.json`` and
``tokenizer_config.json`` parsed, ``tokenizer.json`` walked for the count
of its vocabulary, never parsed
(:func:`~pitloom.extract.ai_model.hf_tokenizer.count_vocabulary`); the
other tokenizer files
(:data:`~pitloom.extract.ai_model.hf_tokenizer.TOKENIZER_FILE_NAMES`) are
only hashed, to be listed as files of the model.

What a sidecar holds is the text of whoever made the folder: each is read
up to its limit and no further, never whole when over it, and hashed in
chunks whatever its size (the limit bounds what is parsed, never what is
listed; hashing has no ceiling of its own). A parsed document does not
outlive the read: only what the file's own mapping keeps of it
(:attr:`JsonObject.keep`: the fields) or the count is returned and
remembered. A
file is there when the model's producer says so: on disk, a
regular file of that exact name (a directory, a FIFO or a dangling link
under the name is no file there); in a project scan, a file of the
build's list. A file that is not there is quiet; so is a Git LFS pointer
in the file's place (its text is not the content it stands for: listed
without a digest, nothing parsed). One that cannot be read (or is no
regular file by the time it is opened: never opened to wait), is over a
limit, is not JSON its read can follow or holds no JSON object says one
``WARNING:`` per read and gives no fact (:class:`Problem`); the model is
still read. A scan reads each file once (:class:`SidecarCache`), so it
says the line once; a second run in one process says it again. In a Git
URL's temporary clone a link out of the clone is not followed
(``file-unreadable/outside-repository``; it is not listed either);
elsewhere a link is followed wherever it leads, as a Hugging Face cache's
``snapshots/`` links into ``blobs/``.

See also: :mod:`pitloom.extract._model_sidecar_facts` (the facts and their
claims), :mod:`pitloom.extract.ai_model.hf_config` and
:mod:`pitloom.extract.ai_model.hf_tokenizer` (the mappings and the limits).
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from os import fstat
from pathlib import Path, PurePath
from typing import Any, BinaryIO, Final, NamedTuple

from pitloom.core import claim as cm
from pitloom.core.claim.kind_names import KIND_COMPANION_FILE
from pitloom.core.claim.outcome_names import REASON_SOURCE_MALFORMED
from pitloom.core.clone_mark import clone_path, in_remote_clone, remote_clone_url
from pitloom.core.file_hash import CHUNK_BYTES, DigestHasher, HexDigests
from pitloom.core.internal_error import reraise_internal
from pitloom.core.lfs_pointer import LFS_POINTER_MAX_BYTES, parse_lfs_pointer
from pitloom.core.path_confine import OutsideRootError
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.run_settings import SETTING_READER_MODEL_LIMIT, setting_reason
from pitloom.core.source_path import NAMELESS, source_path
from pitloom.extract._beside import open_regular, shown_beside
from pitloom.extract._model_directory_walk import (
    DANGLING,
    LFS_POINTER,
    NOT_REGULAR,
    OUTSIDE_CLONE,
    UNREADABLE,
    ListedFile,
    measure_file,
)
from pitloom.extract.ai_model.hf_config import (
    CONFIG_FILE,
    GENERATION_CONFIG_FILE,
    MODEL_CONFIG_CAP,
    MODEL_CONFIG_CONTAINERS_CAP,
    TOKENIZER_CONFIG_FILE,
    ConfigFields,
    config_fields,
    over_containers,
)
from pitloom.extract.ai_model.hf_tokenizer import (
    TOKENIZER_FILE_NAMES,
    TOKENIZER_JSON,
    TOKENIZER_JSON_CAP,
    NotAnObject,
    TokenizerMalformed,
    count_vocabulary,
)
from pitloom.messages import emit
from pitloom.messages.files import (
    FILE_UNREADABLE_OUTSIDE_REPOSITORY,
    Cap,
    warn_file_unreadable,
    warn_over_cap,
)
from pitloom.messages.text import JSON_MALFORMED

__all__ = [
    "CONFIG_USE",
    "LIMITS",
    "JsonObject",
    "Limits",
    "PARSED_FILES",
    "SIDECAR_FILES",
    "TOKENIZER_USE",
    "Problem",
    "SidecarCache",
    "SidecarFolder",
    "SidecarRead",
    "read_sidecar",
    "sidecar_folder",
]

log = logging.getLogger(__name__)

#: What a config file is read for, as its lines say it: one of
#: :data:`pitloom.messages.READ_USES`.
CONFIG_USE: Final = "for the model config"
#: What ``tokenizer.json`` is read for.
TOKENIZER_USE: Final = "for the tokenizer"
#: What a file over a limit is said to leave out.
_NOT_READ: Final = "no fact read from it"


class JsonObject(NamedTuple):
    """How a file parsed into the JSON object it holds is read: the limit
    on the arrays and objects it opens, and what is kept of the object."""

    #: On the arrays and objects it opens.
    containers: Cap
    #: What is kept of the object it holds: the facts, never the object.
    keep: Callable[[Mapping[str, Any]], object]


class Limits(NamedTuple):
    """The limit on a file read as JSON, what it is read for and how."""

    #: On its bytes.
    size: Cap
    #: What it is read for, as its lines say it.
    use: str
    #: How it is parsed; ``None``: never parsed, its bytes walked for the
    #: count of its vocabulary
    #: (:func:`~pitloom.extract.ai_model.hf_tokenizer.count_vocabulary`).
    parse: JsonObject | None


def _config(data: Mapping[str, Any]) -> ConfigFields:
    return config_fields(data, None, None)


def _generation(data: Mapping[str, Any]) -> ConfigFields:
    return config_fields(None, data, None)


def _tokenizer_config(data: Mapping[str, Any]) -> ConfigFields:
    return config_fields(None, None, data)


def _config_limits(keep: Callable[[Mapping[str, Any]], object]) -> Limits:
    return Limits(
        MODEL_CONFIG_CAP, CONFIG_USE, JsonObject(MODEL_CONFIG_CONTAINERS_CAP, keep)
    )


#: The files read as JSON, each with its limits and what is kept of it:
#: of a config file its fields
#: (:class:`~pitloom.extract.ai_model.hf_config.ConfigFields`), of
#: ``tokenizer.json`` the size of its vocabulary.
LIMITS: Final = {
    CONFIG_FILE: _config_limits(_config),
    GENERATION_CONFIG_FILE: _config_limits(_generation),
    TOKENIZER_CONFIG_FILE: _config_limits(_tokenizer_config),
    TOKENIZER_JSON: Limits(TOKENIZER_JSON_CAP, TOKENIZER_USE, None),
}
#: The files read as JSON.
PARSED_FILES: Final = tuple(LIMITS)
#: Every file looked for beside a model, each once, in name order.
SIDECAR_FILES: Final = tuple(sorted({*PARSED_FILES, *TOKENIZER_FILE_NAMES}))


class Problem(NamedTuple):
    """Why a sidecar that is there gave no fact: the outcome of its source,
    with the reason and the ``Note`` (the limit reached)."""

    outcome: cm.Outcome
    reason: str
    note: str | None = None


class SidecarRead(NamedTuple):
    """What one sidecar gave."""

    #: What its mapping kept of the JSON object it holds
    #: (:attr:`JsonObject.keep`), or the count of the vocabulary; ``None``
    #: when it is not read as JSON, or gave none.
    facts: object = None
    #: Its record as a file of the model, with its digests when measured;
    #: ``None`` when it is no file to list (absent, a directory, a FIFO).
    listed: ListedFile | None = None
    #: Why it gave no fact, when it is there and gave none.
    problem: Problem | None = None


@dataclass(frozen=True)
class SidecarFolder:
    """The files beside one model on disk, as its producer knows them.

    Attributes:
        shown: The model as messages name it; a sidecar is named beside it.
        present: Whether a file of a given name (a bare name) is beside
            the model, spelt exactly so.
        path_of: Where that file is on disk; ``None``: nowhere known.
        measured: The digests the producer already holds of it, else
            ``None``; ``None`` here: none known.
        kind: The source kind of a claim made from a file there:
            ``companion-file``, or ``repository`` in a Git URL's clone.
        container: What a claim names as holding the file: the folder, by
            its path below the project it was found in (``None`` for the
            project's own directory), else by its name alone (never a
            machine path, and the same however the model was spelt); in
            a clone, the repository's URL.
    """

    shown: str
    present: Callable[[str], bool]
    path_of: Callable[[str], Path | None]
    measured: Callable[[str], HexDigests | None] | None
    kind: cm.SourceKind
    container: str | None

    def source(self, name: str, pointer: str | None = None) -> cm.SourceRef:
        """The file *name* there as the source of a claim or an outcome,
        at the JSON Pointer *pointer* of its content: named by its path in
        the repository in a clone, else by its own name."""
        label = name
        path = self.path_of(name)
        if self.kind == cm.KIND_REPOSITORY and path is not None:
            label = clone_path(path) or name
        location = None if pointer is None else f"#{pointer}"
        return cm.SourceRef(
            label=label, kind=self.kind, location=location, container=self.container
        )


def sidecar_folder(
    folder: Path,
    shown: str,
    present: Callable[[str], bool],
    *,
    path_of: Callable[[str], Path | None] | None = None,
    measured: Callable[[str], HexDigests | None] | None = None,
    root: PurePath | None = None,
) -> SidecarFolder:
    """The :class:`SidecarFolder` of the model named *shown* whose files
    beside it are in *folder* on disk (*present* says which; *path_of*
    where, default in *folder*; *measured*: digests already held). The
    folder is named from *root*, a project's directory, and with none (a
    model named on its own) by its name alone, however the model was
    spelt: :func:`~pitloom.core.source_path.source_path`."""
    where: Callable[[str], Path | None] = path_of or folder.joinpath
    if in_remote_clone():
        return SidecarFolder(
            shown, present, where, measured, cm.KIND_REPOSITORY, remote_clone_url()
        )
    named = source_path(folder, root)
    return SidecarFolder(
        shown,
        present,
        where,
        measured,
        KIND_COMPANION_FILE,
        None if named == NAMELESS else named,
    )


class _Bytes(NamedTuple):
    """What one open of a sidecar gave."""

    #: Its first bytes, one more than the limit at most.
    head: bytes
    #: Its record as a file of the model when it was hashed here.
    listed: ListedFile | None


def _consume(handle: BinaryIO, limit: int, name: str, hashed: bool) -> _Bytes:
    """Read *handle* once: at most *limit* + 1 bytes to parse (no more
    asked for than the file's size says, so a small file takes no buffer
    of the limit's size), then, when *hashed*, the rest in chunks (never
    whole) for its digests, whatever the limit on what is parsed. A Git
    LFS pointer is recorded as one, with no digest."""
    size = fstat(handle.fileno()).st_size
    head = handle.read(min(limit, size) + 1)
    if size < len(head) <= limit:  # it grew since: what is there now
        head += handle.read(limit + 1 - len(head))
    if not hashed:
        return _Bytes(head, None)
    hasher = DigestHasher()
    hasher.update(head)
    while chunk := handle.read(CHUNK_BYTES):
        hasher.update(chunk)
    read = hasher.digests()
    if read.lfs_pointer is not None:
        return _Bytes(head, ListedFile(name, size=read.size, unmeasured=LFS_POINTER))
    digests = read.hex()
    return _Bytes(head, ListedFile(name, digests.sha256, digests.sha512, read.size))


def _opened(path: Path, name: str, shown: str, hashed: bool) -> _Bytes | Problem | None:
    """:func:`_consume` of the parsed sidecar *path* (named *shown*);
    ``None`` when it is absent (a dangling link too), quietly; a
    :class:`Problem` with one ``WARNING:`` when it cannot be read. A link
    out of a Git URL's clone is said, and gives neither: it is the host's
    file, no file of the model."""
    limit, use, _ = LIMITS[name]
    try:
        with open_regular(path) as handle:
            return _consume(handle, limit.limit, name, hashed)
    except OutsideRootError:
        emit(log, FILE_UNREADABLE_OUTSIDE_REPOSITORY, logging.WARNING, file=shown)
        return None
    except OSError as exc:
        if is_missing_errno(exc):
            return None
        warn_file_unreadable(log, exc, file=shown, use=use)
        return Problem(cm.OUTCOME_FAILED, cm.REASON_FILE_UNREADABLE)


def _said(exc: Exception) -> Exception:
    """*exc*, a failure to parse, as its line says it: the two whose text
    is the interpreter's own advice (a nesting over its recursion limit;
    an integer over its digit limit, the one :class:`ValueError` a parse
    raises that is no decoding error) in Pitloom's words."""
    if isinstance(exc, RecursionError):
        return ValueError("arrays and objects nested too deeply")
    if isinstance(exc, (json.JSONDecodeError, UnicodeDecodeError)):
        return exc
    return ValueError("an integer of too many digits")


def _malformed() -> SidecarRead:
    """What a sidecar that is not the JSON its read needs gives."""
    return SidecarRead(problem=Problem(cm.OUTCOME_FAILED, REASON_SOURCE_MALFORMED))


def _counted(raw: bytes, shown: str, use: str) -> SidecarRead:
    """The size of the vocabulary of ``tokenizer.json`` (named *shown*),
    whose bytes are *raw*, counted by a walk of them: never parsed. A
    :class:`Problem` with one ``WARNING:`` (``json-malformed``) when the
    walk cannot follow it or its top level is no object."""
    try:
        return SidecarRead(count_vocabulary(raw))
    except NotAnObject:
        emit(log, JSON_MALFORMED, logging.WARNING, file=shown, use=use)
    except TokenizerMalformed as exc:
        emit(log, JSON_MALFORMED, logging.WARNING, file=shown, use=use, failure=exc)
    return _malformed()


def _parsed(raw: bytes, name: str, shown: str) -> SidecarRead:
    """What the mapping of the sidecar *name* (named *shown*) keeps of the
    JSON object *raw*, its bytes, holds: the object itself is dropped
    here (``tokenizer.json`` is walked instead: :func:`_counted`). A
    :class:`Problem` with one ``WARNING:`` when the file is over its limit
    of arrays and objects (``over-cap``), does not parse
    (``json-malformed``; a UTF-8 byte order mark is allowed, as the
    parsers of the format accept it) or holds no object."""
    _, use, parse = LIMITS[name]
    if parse is None:
        return _counted(raw, shown, use)
    containers, keep = parse
    if over_containers(raw, containers.limit):
        warn_over_cap(log, containers, shown, _NOT_READ)
        return SidecarRead(problem=_over(containers.note))
    try:
        # Bytes, not text: a UTF-8 BOM is accepted, as the Hub route does.
        data = json.loads(raw)
    # Any ValueError: a JSONDecodeError, bytes that are not UTF-8, an integer
    # over Python's digit limit; a RecursionError: nesting too deep to parse.
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        emit(
            log,
            JSON_MALFORMED,
            logging.WARNING,
            file=shown,
            use=use,
            failure=_said(exc),
        )
        return _malformed()
    if not isinstance(data, dict):
        emit(log, JSON_MALFORMED, logging.WARNING, file=shown, use=use)
        return _malformed()
    return SidecarRead(keep(data))


def _over(note: str) -> Problem:
    """The :class:`Problem` of a sidecar over a fixed limit on the whole of
    it, the limit in its ``Note``: nothing of it is parsed."""
    return Problem(cm.OUTCOME_REFUSED, setting_reason(SETTING_READER_MODEL_LIMIT), note)


def read_sidecar(
    path: Path, name: str, shown: str, *, known: HexDigests | None = None
) -> SidecarRead:
    """Read the sidecar *name* at *path* (named *shown* in messages), once:
    what its mapping keeps of it when it is one of :data:`PARSED_FILES`,
    read up to its limits, and its record as a file of the model (its
    digests *known*, else measured here in chunks; none for a file that is
    no regular file). See the module docstring for what is said."""
    record: ListedFile | None = None
    if known is not None and known.sha512 is not None:
        record = ListedFile(name, known.sha256, known.sha512)
    if name not in LIMITS:
        record = record or measure_file(path, name, shown, log)
        return SidecarRead(listed=record if _is_file(record) else None)
    got = _opened(path, name, shown, record is None)
    if got is None:
        return SidecarRead()
    if isinstance(got, Problem):
        if record is None and os.path.isfile(path):
            record = ListedFile(name, unmeasured=UNREADABLE)
        return SidecarRead(listed=record, problem=got)
    record = record or got.listed
    byte_cap = LIMITS[name].size
    if _is_pointer(got.head):
        log.debug("%s is a Git LFS pointer; nothing parsed", name)
        return SidecarRead(listed=record)
    if len(got.head) > byte_cap.limit:
        warn_over_cap(log, byte_cap, shown, _NOT_READ)
        return SidecarRead(listed=record, problem=_over(byte_cap.note))
    return _parsed(got.head, name, shown)._replace(listed=record)


def _is_pointer(head: bytes) -> bool:
    """Whether *head*, the bytes read of a file, is a Git LFS pointer: a
    pointer is short, so only a short file is asked and none is copied."""
    return len(head) < LFS_POINTER_MAX_BYTES and parse_lfs_pointer(head) is not None


#: What a record says of a name that is no file of the model to list.
_NO_FILE: Final = (NOT_REGULAR, DANGLING, OUTSIDE_CLONE)


def _is_file(record: ListedFile | None) -> bool:
    """Whether *record* is of a file to list: measured, or a file not
    measured that is there (a Git LFS pointer, one that could not be
    read); not a directory, a FIFO, a dangling link or, in a Git URL's
    clone, a link out of it."""
    return record is not None and record.unmeasured not in _NO_FILE


# pylint: disable-next=too-few-public-methods
class SidecarCache:
    """What each sidecar gave, read for one scan: a scan makes one and
    passes it to every model it reads, so a checkpoint of many shards in
    one folder opens, parses and hashes each sidecar once, and says a
    line about it once. It holds what a read returns (the facts kept, the
    digests, the outcome), never a parsed document, so its size does not
    grow with the files' own. Nothing outlives the scan that made it."""

    def __init__(self) -> None:
        self._read: dict[str, SidecarRead] = {}

    def read(self, folder: SidecarFolder, name: str) -> SidecarRead:
        """:func:`read_sidecar` of the file *name* of *folder*, read on the
        first ask; nothing for a name that is not there."""
        path = folder.path_of(name) if folder.present(name) else None
        if path is None:
            return SidecarRead()
        key = os.fspath(path)
        found = self._read.get(key)
        if found is None:
            known = None if folder.measured is None else folder.measured(name)
            found = self._read[key] = read_sidecar(
                path, name, shown_beside(folder.shown, name), known=known
            )
        return found
