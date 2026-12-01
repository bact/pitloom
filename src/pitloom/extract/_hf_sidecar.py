# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Hugging Face config files beside a local model file: ``config.json``,
``generation_config.json`` and ``tokenizer_config.json`` in the model file's
own directory (never a parent or a subdirectory, which commonly holds
another export such as ``onnx/``) describe every model file there.

They are read as the Hub route reads a repository's copies, through the one
mapping (:func:`~pitloom.extract.ai_model.hf_config.config_fields`), and
fill only what the model file's own reader left absent: the file's
statement wins, and a model card (read later, by
:mod:`pitloom.enrich.readme`) fills only what is still absent. Each value
is ``declared``, its provenance naming the config file and key.

The model's tokenizer is recorded from ``tokenizer_config.json`` and
``tokenizer.json`` too, through
:func:`~pitloom.extract.ai_model.tokenizer_facts.tokenizer_info` (the Hub
route calls it for ``tokenizer_config.json``): the class and maximum length
are not also set in ``extra_data``. The tokenizer files found beside the
model (:data:`~pitloom.extract.ai_model.tokenizer_facts.TOKENIZER_FILE_NAMES`)
are listed with their measured digests, read in chunks with no cap: the cap
bounds what is parsed, never what is reported. A format whose file states
its own architecture and tokenizer (:data:`SELF_DESCRIBING_FORMATS`: GGUF)
takes nothing from the folder, whose files describe the checkpoint it was
converted from.

Each file is opened once per scan (:class:`SidecarCache`): every model file
of one folder shares what it holds, and one that is parsed and hashed is
both from that one read.

A config file that is absent is quiet. One that cannot be read, is no
regular file (a directory, a FIFO: never opened to wait), is over
:data:`~pitloom.extract.ai_model.hf_config.MODEL_CONFIG_CAP` (``tokenizer.json``:
:data:`~pitloom.extract.ai_model.tokenizer_facts.TOKENIZER_JSON_CAP`, and it
is still listed with its digest), does not parse as JSON or holds no JSON
object says one ``WARNING:`` and sets nothing; the model is still read.
In a Git URL's temporary clone a link out of the clone is not followed
(``file-unreadable/outside-repository``); elsewhere a link is followed, as a
Hugging Face cache's ``snapshots/`` links into ``blobs/``.

It runs after the model file's reader, not as one: its lines are its own,
not relayed under the scan's ``FORMAT=``/``FILE=`` frame.

See also: :mod:`pitloom.extract.ai_model.hf_config` (the mapping) and
:func:`pitloom.extract.scanner.read_model_candidate` (its one caller, for
every surface that reads a local model file).
"""

from __future__ import annotations

import functools
import json
import logging
import os
import stat
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, BinaryIO, Final, NamedTuple, TypeVar

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.clone_mark import in_remote_clone, remote_clone_root
from pitloom.core.evidence import DECLARED, Fact, evidence_segment, record_fact
from pitloom.core.file_hash import CHUNK_BYTES, DigestHasher
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_confine import (
    NotRegularFileError,
    OutsideRootError,
    open_inside,
    open_nonblocking,
)
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.core.tokenizer_metadata import TokenizerFile, attach_tokenizer
from pitloom.extract.ai_model.hf_config import (
    CONFIG_FILE,
    CONFIG_FILES,
    GENERATION_CONFIG_FILE,
    MODEL_CONFIG_CAP,
    TOKENIZER_CONFIG_FILE,
    ConfigFields,
    Stated,
    config_fields,
)
from pitloom.extract.ai_model.tokenizer_facts import (
    TOKENIZER_FILE_NAMES,
    TOKENIZER_JSON,
    TOKENIZER_JSON_CAP,
    tokenizer_info,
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
    "SELF_DESCRIBING_FORMATS",
    "SIDECAR_SOURCE",
    "SidecarCache",
    "fill_from_folder",
    "fill_from_sidecars",
    "open_regular",
    "shown_beside",
]

log = logging.getLogger(__name__)

_T = TypeVar("_T")

#: What a config file over its cap is said to leave out.
_NOT_READ: Final = "not read"
#: The same for a tokenizer file over its cap: it is still hashed and listed.
_NOT_PARSED: Final = "not parsed; listed with its digest"

#: The provenance ``Source:`` of a value a config file states; its
#: ``File:`` is the config file's name, which sits beside the model file
#: (never a path: the SBOM names a local model by its own name alone).
SIDECAR_SOURCE: Final = "Hugging Face model folder"
#: The formats whose file states its own architecture and tokenizer: a GGUF
#: quantisation in its source checkpoint's folder is not described by that
#: folder's ``config.json`` or ``tokenizer*.json``, which describe the
#: source, so the sidecar fill is skipped for it.
SELF_DESCRIBING_FORMATS: Final = frozenset({AiModelFormat.GGUF})
#: What a config file is read for, as its lines say it: one of
#: :data:`pitloom.messages.READ_USES`.
_CONFIG_USE = "for the model config"
#: What ``tokenizer.json`` and the other tokenizer files are read for.
_TOKENIZER_USE = "for the tokenizer"
#: The files parsed as JSON, in the order :func:`config_fields` reads them.
_PARSED: Final = (*CONFIG_FILES, TOKENIZER_JSON)
#: Every file read beside a model, each once, in name order.
_SIDECARS: Final = tuple(sorted({*_PARSED, *TOKENIZER_FILE_NAMES}))


def shown_beside(shown: str, name: str) -> str:
    """*name* in the directory of the model file named *shown*, as messages
    name the model (a separator of this system's kept as written)."""
    cut = max(shown.rfind(sep) for sep in ("/", os.sep, os.altsep) if sep)
    return shown[: cut + 1] + name


def open_regular(path: Path) -> BinaryIO:
    """*path* opened for binary reading when it is a regular file: a FIFO
    opens without waiting for a writer and, like a directory or a device,
    is refused before any read. In a Git URL's clone, through
    :func:`~pitloom.core.path_confine.open_inside` (the clone, or the
    model's directory when its root is not known, is the bound).

    Raises:
        NotRegularFileError: It is no regular file.
        OutsideRootError: In a clone, it leads out of it.
        OSError: It cannot be looked at or opened.
    """
    if in_remote_clone():
        root = remote_clone_root()
        return open_inside(path, path.parent if root is None else Path(root))
    if not stat.S_ISREG(os.stat(path).st_mode):
        raise NotRegularFileError
    # pylint: disable-next=consider-using-with
    handle = open(path, "rb", opener=open_nonblocking)  # closed by the caller
    if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
        handle.close()
        raise NotRegularFileError  # replaced since the look
    return handle


def _with_file(
    path: Path, shown: str, read: Callable[[BinaryIO], _T], *, use: str
) -> _T | None:
    """What *read* makes of the open regular file *path* (named *shown*,
    read *use*); ``None`` when it is not read (one ``WARNING:``; a dangling
    link is absent, quietly). The caller checks it is there."""
    try:
        with open_regular(path) as handle:
            return read(handle)
    except OutsideRootError:
        emit(
            log,
            FILE_UNREADABLE_OUTSIDE_REPOSITORY,
            logging.WARNING,
            file=shown,
            once=f"model-config-outside:{path}",
        )
        return None
    except OSError as exc:
        if not is_missing_errno(exc):  # a dangling link is absent
            warn_file_unreadable(
                log,
                exc,
                file=shown,
                use=use,
                once=f"model-config-unreadable:{path}",
            )
        return None


class _Read(NamedTuple):
    """What one open of a sidecar file gave."""

    #: Its bytes when it is parsed and within its cap, else ``None``.
    head: bytes | None
    #: Whether it is parsed and over its cap.
    over: bool
    #: Its SHA-256 and SHA-512 (lowercase hex) when it is hashed and no Git
    #: LFS pointer (whose text is not the content it stands for).
    digests: tuple[str, str] | None


def _consume(handle: BinaryIO, cap: Cap | None, hashed: bool) -> _Read:
    """Read *handle* once: at most ``cap.limit + 1`` bytes to parse (none
    when *cap* is ``None``), then, when *hashed*, the rest in chunks (never
    whole) for its digests, whatever the cap on what is parsed."""
    head = b"" if cap is None else handle.read(cap.limit + 1)
    over = cap is not None and len(head) > cap.limit
    if not hashed:
        return _Read(None if over or cap is None else head, over, None)
    hasher = DigestHasher()
    hasher.update(head)
    while chunk := handle.read(CHUNK_BYTES):
        hasher.update(chunk)
    digests = hasher.digests()
    measured = (
        None
        if digests.lfs_pointer is not None
        else (digests.sha256.hex(), digests.sha512.hex())
    )
    return _Read(None if over or cap is None else head, over, measured)


def _parse(raw: bytes, path: Path, shown: str, use: str) -> dict[str, Any] | None:
    """The JSON object *raw*, the bytes of the sidecar *path* (named
    *shown*), holds, or ``None`` with one ``WARNING:`` (once per file and
    process) when it does not parse (``json-malformed``; a UTF-8 byte order
    mark is allowed, as JSON parsers of the format accept it) or holds no
    object."""
    once = f"model-config-malformed:{path}"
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
            once=once,
            file=shown,
            use=use,
            failure=exc,
        )
        return None
    if not isinstance(data, dict):
        emit(log, JSON_MALFORMED, logging.WARNING, once=once, file=shown, use=use)
        return None
    return data


def _listing(folder: Path) -> frozenset[str]:
    """The names in *folder*, as spelled on disk: a case-insensitive file
    system also finds ``Config.json`` for ``config.json``, which a
    case-sensitive one does not, so a name is there only as listed. Empty
    when it cannot be listed."""
    try:
        with os.scandir(folder) as entries:
            return frozenset(entry.name for entry in entries)
    except OSError:
        return frozenset()


class _Folder(NamedTuple):
    """What the sidecar files of one folder hold."""

    #: File name -> the JSON object it holds (``None``: absent or not read).
    parsed: Mapping[str, dict[str, Any] | None]
    #: The tokenizer files there, sorted by name, with measured digests.
    files: tuple[TokenizerFile, ...]


def _read_one(
    path: Path, named: str, hashed: bool
) -> tuple[dict[str, Any] | None, TokenizerFile | None]:
    """Open the sidecar *path* (named *named*) once: what it holds when it
    is one :data:`_PARSED` names, parsed up to its cap (over it, one
    ``over-cap`` and nothing parsed), and, when *hashed*, its tokenizer
    file with its digests (``None`` when it could not be read: no digest
    is not no file)."""
    name = path.name
    parse = name in _PARSED
    # tokenizer.json holds the whole vocabulary: a cap of its own.
    cap = TOKENIZER_JSON_CAP if name == TOKENIZER_JSON else MODEL_CONFIG_CAP
    read = functools.partial(_consume, cap=cap if parse else None, hashed=hashed)
    if name in CONFIG_FILES:
        use, got = _CONFIG_USE, _with_file(path, named, read, use=_CONFIG_USE)
    else:
        use = _TOKENIZER_USE
        got = _with_file(path, named, read, use=_TOKENIZER_USE)
    listed = None
    if hashed:
        measured = None if got is None else got.digests
        listed = TokenizerFile(name, *(measured or (None, None)))
    if got is not None and got.over:
        outcome = _NOT_PARSED if hashed else _NOT_READ
        warn_over_cap(log, cap, named, outcome, once=True, key=str(path))
    elif got is not None and got.head is not None:
        return _parse(got.head, path, named, use), listed
    return None, listed


def _read_folder(folder: Path, shown: str) -> _Folder:
    """Read each sidecar file of *folder* (the model file named *shown* is
    in it) once (:func:`_read_one`): parse what :data:`_PARSED` names, and
    hash each tokenizer file (:data:`TOKENIZER_FILE_NAMES`) in chunks with
    no cap: the cap bounds what is parsed, never what is reported. An
    absent tokenizer file, a directory, a FIFO or a dangling link is not
    listed."""
    names = _listing(folder)
    parsed: dict[str, dict[str, Any] | None] = dict.fromkeys(_PARSED)
    files: list[TokenizerFile] = []
    for name in _SIDECARS:
        path = folder / name
        if name not in names or not os.path.lexists(path):
            continue  # absent on every file system
        hashed = name in TOKENIZER_FILE_NAMES and os.path.isfile(path)
        if not (name in _PARSED or hashed):
            continue  # a directory, a FIFO, a dangling link
        data, listed = _read_one(path, shown_beside(shown, name), hashed)
        if name in _PARSED:
            parsed[name] = data
        if listed is not None:
            files.append(listed)
    return _Folder(parsed, tuple(files))


# pylint: disable-next=too-few-public-methods
class SidecarCache:
    """The sidecar files of each folder, read for one scan: a scan makes
    one and passes it to every model file it reads, so a checkpoint of many
    shards in one folder opens, parses and hashes each sidecar once. It is
    scoped to the scan that made it: nothing outlives it, between runs or
    tests."""

    def __init__(self) -> None:
        self._folders: dict[str, _Folder] = {}

    def folder(self, folder: Path, shown: str) -> _Folder:
        """What the sidecar files of *folder* hold, read on first ask (the
        model file named *shown* is in it, for the messages)."""
        key = os.fspath(folder)
        found = self._folders.get(key)
        if found is None:
            found = self._folders[key] = _read_folder(folder, shown)
        return found


def _entry(stated: Stated) -> str:
    """The provenance of *stated*: its file and key, ``declared``."""
    source = provenance_source(SIDECAR_SOURCE, file=stated.file)
    entry = provenance_segment(source, "Field", stated.key)
    return f"{entry} | {evidence_segment(DECLARED)}"


def _record(
    meta: AiModelMetadata,
    field: str,
    stated: Stated | None,
    set_value: Callable[[Any], object],
) -> None:
    """Record *stated* as *meta*'s *field*, declared
    (:func:`~pitloom.core.evidence.record_fact`: never over an entry the
    model file's reader recorded). The caller checks the value is absent."""
    if stated is not None:
        record_fact(
            meta.provenance,
            field,
            Fact.declared(stated.value, SIDECAR_SOURCE),
            set_value,
            entry=_entry(stated),
        )


def _fill(meta: AiModelMetadata, fields: ConfigFields) -> None:
    """Fill each field of *meta* that is absent (``None``, or a key not in
    its map) from *fields*; a value the file states, even an empty one,
    stays."""
    if meta.type_of_model is None:
        set_type = functools.partial(setattr, meta, "type_of_model")
        _record(meta, "type_of_model", fields.type_of_model, set_type)
    if meta.architecture is None:
        set_architecture = functools.partial(setattr, meta, "architecture")
        _record(meta, "architecture", fields.architecture, set_architecture)
    if meta.model_family is None:  # a GGUF file's general.basename wins
        set_family = functools.partial(setattr, meta, "model_family")
        _record(meta, "model_family", fields.model_family, set_family)
    # The tokenizer's class and length (fields.extra_data) are recorded as the
    # model's tokenizer (fill_from_sidecars), as the Hub route records them.
    for key, stated in fields.hyperparameters.items():
        if key not in meta.hyperparameters:
            set_item = functools.partial(meta.hyperparameters.__setitem__, key)
            _record(meta, f"hyperparameters.{key}", stated, set_item)


def fill_from_sidecars(
    meta: AiModelMetadata,
    model_file: Path,
    shown: str,
    cache: SidecarCache | None = None,
) -> None:
    """Fill what *meta*, read from the local *model_file* (named *shown* in
    messages), leaves absent from the Hugging Face config files in
    *model_file*'s directory (see the module docstring), and record its
    tokenizer there (``tokenizer_config.json``, ``tokenizer.json`` and the
    tokenizer files, with their digests) under what the model file states.
    The folder is read through *cache*, the scan's (a new one when none is
    given: one model file). Called once per model, before its entries are
    capped and its text settled; never for a format of
    :data:`SELF_DESCRIBING_FORMATS` (the caller's choice)."""
    fill_from_folder(meta, model_file.parent, shown, cache)


def fill_from_folder(
    meta: AiModelMetadata,
    folder_path: Path,
    shown: str,
    cache: SidecarCache | None = None,
) -> None:
    """:func:`fill_from_sidecars` from the files of the folder
    *folder_path*: the one a model directory is in (its own name may not be
    its name on disk: a Git URL's clone root)."""
    folder = (cache or SidecarCache()).folder(folder_path, shown)
    parsed = folder.parsed
    _fill(
        meta,
        config_fields(
            parsed[CONFIG_FILE],
            parsed[GENERATION_CONFIG_FILE],
            parsed[TOKENIZER_CONFIG_FILE],
        ),
    )
    attach_tokenizer(
        meta,
        tokenizer_info(
            parsed[TOKENIZER_CONFIG_FILE],
            parsed[TOKENIZER_JSON],
            folder.files,
            SIDECAR_SOURCE,
        ),
    )
