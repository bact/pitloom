# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which model of a directory a run of the Model Provenance Kit is of.

The kit is given a directory, not a file, and its report names no file.
Kit 1.2.0 (``services/model_loader.py``, ``load_state_dict``) loads the
weights under the names it knows, the first that loads: of the
safetensors pair ``model.safetensors`` or the shards
``model.safetensors.index.json`` lists in its ``weight_map`` (any name, in
a subdirectory too), then of the PyTorch pair ``pytorch_model.bin`` or the
shards ``pytorch_model.bin.index.json`` lists (the index first, and its
streaming path tries the safetensors index first too). It tests a name
with ``os.path.isfile``, which on a file system with no letter case
matches any spelling. When one fails to load it goes on to the next
without saying so, and last to ``transformers``' ``AutoModel`` (5.5.4, the
version the kit installs), which loads the four names, or what
``config.json``'s ``transformers_weights`` names (a ``*.safetensors``
file, a ``*.safetensors.index.json`` or ``adapter_model.bin``). It reads
that key from another file when ``config.json`` has
``configuration_files``, and with ``peft`` installed it adds the adapter
weights ``adapter_config.json`` points at.

A run's report is recorded as a claim about a file's content, so it is
recorded of one file, and only of a file the kit loads (:func:`kit_folder`).
Of the four, the one the kit tries first (:data:`KIT_ORDER`) is the one:

- each of the four there is spelled exactly so in the listing, and what
  the one names is the model's file alone (the file itself, or an index
  whose ``weight_map`` lists only it): the run is of that file;
- one of them is spelled otherwise in the listing: which file the kit
  opened under it cannot be told against the listing, and it is not run;
- the one is an index that lists the model's file among other shards:
  the kit loads them as one model, so the run is of no one file;
- the model's file is not what the one names: another file of the
  directory is loaded, and this one is not scanned;
- none of the four is there: the kit would load nothing (or what
  ``transformers_weights`` names), and is not run for it.

With several of the four there, a run is recorded only once the kit's own
record of what it loaded shows the one (:func:`expected_load`,
:mod:`._kit_loaded`): it goes on to the next without saying so when one
fails to load.

An index and ``config.json`` are read as regular files within a cap, and
decoded as strict UTF-8 as the kit opens them (a byte order mark is
refused: the kit fails on it and falls back to ``AutoModel``). An index
that cannot be read, is no JSON object with a ``weight_map`` object of
file names, or names a file a platform may read as another (one ending
in a dot, a space or a separator, or leaving the directory) gives no run.
A ``config.json`` that cannot be read, has ``configuration_files``, or
whose ``transformers_weights`` names a file other than the model's, gives
none either; so does an ``adapter_config.json`` in the directory, and a
directory whose absolute path ends in white space (the kit strips the
path it is given).

See also: :mod:`pitloom.enrich.provenance_kit._runner` (its caller).
"""

from __future__ import annotations

import json
import os
import posixpath
from os import listdir
from os.path import isfile
from pathlib import Path
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_confine import open_regular_file
from pitloom.extract.ai_model.hf_config import MODEL_CONFIG_MAX_BYTES

__all__ = [
    "INDEX_MAX_BYTES",
    "INDEX_SUFFIX",
    "KIT_FORMATS",
    "KIT_ORDER",
    "LOADED_NAMES",
    "LOAD_SOURCES",
    "OverCap",
    "Unread",
    "cause_note",
    "expected_load",
    "index_shards",
    "json_within",
    "kit_folder",
]

#: The weight formats the kit reads (safetensors, ``torch.save``).
KIT_FORMATS: Final = frozenset({AiModelFormat.SAFETENSORS, AiModelFormat.PYTORCH})
#: The file a folder the kit reads holds.
_CONFIG_NAME: Final = "config.json"

#: What the kit loads of a directory (kit 1.2.0): each weight file by its
#: name, or each index of shards; the rule below needs no order of them.
LOADED_NAMES: Final = (
    "model.safetensors",
    "model.safetensors.index.json",
    "pytorch_model.bin",
    "pytorch_model.bin.index.json",
)
#: :data:`LOADED_NAMES` in the order kit 1.2.0 tries them for a folder:
#: ``model.safetensors``, then the safetensors index, then the PyTorch
#: index, then ``pytorch_model.bin`` (``_try_pytorch_bin`` takes the index
#: when there is one).
KIT_ORDER: Final = (
    "model.safetensors",
    "model.safetensors.index.json",
    "pytorch_model.bin.index.json",
    "pytorch_model.bin",
)
#: What kit 1.2.0's loader records as its ``source`` when it loads each of
#: :data:`KIT_ORDER` (``LoadResult.source``).
LOAD_SOURCES: Final = {
    "model.safetensors": "safetensors",
    "model.safetensors.index.json": "safetensors_sharded",
    "pytorch_model.bin.index.json": "pytorch_bin_raw",
    "pytorch_model.bin": "pytorch_bin_raw",
}
#: The end of the name of an index of shards (of :data:`LOADED_NAMES`).
INDEX_SUFFIX: Final = ".index.json"
#: The most bytes of an index read; a larger one gives no run. An index
#: names each tensor once: hundreds of KiB for the largest models.
INDEX_MAX_BYTES: Final = 8 * 1024 * 1024

#: Why a model is not scanned.
_NO_FOLDER: Final = "it has no local directory (the kit reads a model directory)"
_NOT_READ: Final = "the kit reads safetensors and PyTorch weights only, not {format}"
_NO_CONFIG: Final = (
    "no config.json beside the model file (the kit reads a Hugging Face-style "
    "directory)"
)
_SPACE: Final = (
    "its directory's path starts or ends with white space, which the kit "
    "strips from the path it is given"
)
_UNLISTABLE: Final = (
    "its directory cannot be listed, so the file the kit loads cannot be told"
)
_NOTHING: Final = (
    "its directory lists no file the kit loads (one named exactly "
    "model.safetensors or pytorch_model.bin, or the shards an index of that "
    "name lists)"
)
_SPELLED: Final = (
    "the kit loads {name} of its directory, spelled otherwise in the "
    "directory, so which file it opened cannot be told"
)
_NOT_LOADED: Final = "the kit is given the directory and loads {loaded}, not this file"
_SHARDED: Final = "the kit loads it with the other shards {index} lists, as one model"
_UNREAD_NOTE: Final = "{name} of its directory cannot be read"
_UNREAD: Final = _UNREAD_NOTE + " ({why})"
_LARGE: Final = "larger than {cap} bytes"
_NOT_UTF8: Final = "not UTF-8 without a byte order mark, as the kit reads it"
_INDEX_SHAPE: Final = "no weight_map object of file names"
_INDEX_NAME: Final = (
    "a weight_map file name a platform may read as another: one ending in a "
    "dot, a space or a separator, or leaving the directory"
)
_CONFIG_SHAPE: Final = "no JSON object"
_OTHER_WEIGHTS: Final = (
    "its config.json names another weights file (transformers_weights), "
    "which the kit may load instead"
)
#: The ``config.json`` key ``transformers``' ``AutoModel`` loads from.
_WEIGHTS_KEY: Final = "transformers_weights"
#: The ``config.json`` key naming other config files ``transformers``
#: reads instead (``PreTrainedConfig.get_config_dict``).
_REDIRECT_KEY: Final = "configuration_files"
_REDIRECT: Final = (
    "its config.json has configuration_files, so the kit may read "
    "transformers_weights from another file and load other weights"
)
#: The file whose adapter weights ``AutoModel`` adds with ``peft``.
_ADAPTER_NAME: Final = "adapter_config.json"
_ADAPTER: Final = (
    "its directory holds adapter_config.json, whose adapter weights the "
    "kit may load beside the model's"
)


class _Noted(str):
    """A line's words of why a model is not scanned, with the fixed words
    a source outcome's ``Note`` says instead (:func:`cause_note`): the
    line quotes the system's own words, which differ between platforms."""

    note: str

    def __new__(cls, line: str, note: str) -> _Noted:
        noted = super().__new__(cls, line)
        noted.note = note
        return noted


def cause_note(why: str) -> str:
    """*why* a model is not scanned (:func:`kit_folder`), as a source
    outcome's ``Note`` says it: in words Pitloom fixes."""
    return why.note if isinstance(why, _Noted) else why


def _unread(name: str, why: str) -> str:
    """That *name* of a model's directory cannot be read, and *why*."""
    return _Noted(_UNREAD.format(name=name, why=why), _UNREAD_NOTE.format(name=name))


class Unread(str):
    """Why a file gives no value (:func:`json_within`)."""

    __slots__ = ()


class OverCap(Unread):
    """A file larger than the cap it is read within (:func:`json_within`):
    a caller that warns of a cap tells it from another :class:`Unread`."""

    __slots__ = ()


def json_within(path: str, cap: int) -> object:
    """The JSON value of the regular file *path*, read at most *cap* bytes
    and decoded as strict UTF-8 as the kit opens it (``json.loads`` of the
    bytes would take a byte order mark, UTF-16 and UTF-32); or, as a
    :class:`Unread`, why it gives none (an :class:`OverCap` when it is
    larger than *cap*)."""
    try:
        with open_regular_file(path) as handle:
            raw = handle.read(cap + 1)
    except OSError as exc:
        return Unread(exc.strerror or "not a regular file")
    if len(raw) > cap:
        return OverCap(_LARGE.format(cap=cap))
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return Unread(_NOT_UTF8)
    if text.startswith("\ufeff"):
        return Unread(_NOT_UTF8)
    try:
        return json.loads(text)
    # A RecursionError: nesting too deep to parse.
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return Unread("not JSON")


def _shard_name(name: str) -> str | None:
    """*name*, a ``weight_map`` value, as a path below the index's
    directory with ``/`` separators; ``None`` when a platform may open it
    as another file (Windows drops a trailing dot or space) or outside the
    directory."""
    if not name or name[-1] in "./\\ " or "\0" in name:
        return None
    path = name.replace("\\", "/")
    parts = path.split("/")
    if posixpath.isabs(path) or ".." in parts or ":" in parts[0]:
        return None
    return posixpath.normpath(path)


def index_shards(path: str) -> frozenset[str] | Unread:
    """The files the index *path* lists (``weight_map`` values), each as a
    path below its directory; or why it gives none."""
    data = json_within(path, INDEX_MAX_BYTES)
    if isinstance(data, Unread):
        return data
    weight_map = data.get("weight_map") if isinstance(data, dict) else None
    if not isinstance(weight_map, dict) or not weight_map:
        return Unread(_INDEX_SHAPE)
    files = list(weight_map.values())
    if not all(isinstance(name, str) and name for name in files):
        return Unread(_INDEX_SHAPE)
    names = {_shard_name(name) for name in files}
    if None in names:
        return Unread(_INDEX_NAME)
    return frozenset(name for name in names if name is not None)


def _loaded(folder: str, name: str) -> tuple[str, frozenset[str]] | str:
    """What the kit loads by *name* (one of :data:`LOADED_NAMES`) of
    *folder*: how a line names it, and the files; or, for an index that
    gives no list of shards, why."""
    if not name.endswith(INDEX_SUFFIX):
        return f"{name} of it", frozenset({name})
    files = index_shards(os.path.join(folder, name))
    if isinstance(files, Unread):
        return _unread(name, files)
    return f"the files {name} lists", files


def _present(folder: str) -> tuple[list[str], set[str]] | None:
    """Those of :data:`LOADED_NAMES` the kit finds in *folder*, by its own
    test (``os.path.isfile``, any letter case where the file system has
    none), and the names *folder* lists; ``None`` when it cannot be
    listed."""
    try:
        listed = set(listdir(folder))
    except OSError:
        return None
    # isfile follows a link and never raises: a dangling one, a directory
    # or a FIFO is none.
    found = [n for n in KIT_ORDER if isfile(os.path.join(folder, n))]
    return found, listed


def expected_load(folder: str) -> str | None:
    """The ``source`` the kit's loader must record for a run of *folder*
    (:func:`kit_folder` gave it) to be of the one it tries first
    (:data:`LOAD_SOURCES`), when *folder* holds several of
    :data:`KIT_ORDER`; ``None`` when it holds one, which needs no check."""
    present = _present(folder)
    if present is None or len(present[0]) < 2:
        return None
    return LOAD_SOURCES[present[0][0]]


def _not_the_loaded_file(folder: str, file_name: str) -> str | None:
    """Why a run of the kit on *folder* is not recorded of its file
    *file_name*; ``None`` when it is the file the run is of (the module
    docstring's rule)."""
    present = _present(folder)
    if present is None:
        return _UNLISTABLE
    found, listed = present
    if not found:
        return _NOTHING
    spelled = next((name for name in found if name not in listed), None)
    if spelled is not None:
        return _SPELLED.format(name=spelled)
    return _not_of_the_one(folder, found[0], file_name)


def _not_of_the_one(folder: str, name: str, file_name: str) -> str | None:
    """Why the run of *folder*, whose one of :data:`LOADED_NAMES` is
    *name*, is not of its file *file_name*; ``None`` when it is."""
    loaded = _loaded(folder, name)
    if isinstance(loaded, str):
        return loaded
    shown, files = loaded
    if file_name not in files:
        return _NOT_LOADED.format(loaded=shown)
    return _SHARDED.format(index=name) if len(files) > 1 else None


def _other_weights(folder: str, file_name: str) -> str | None:
    """Why what ``AutoModel`` reads of *folder*, when the kit falls back to
    it, gives no run of *file_name*: an adapter beside it, a
    ``config.json`` that cannot be read, that names other config files, or
    whose ``transformers_weights`` names another file."""
    # lexists: anything by that name, a dangling link too, may be read.
    if os.path.lexists(os.path.join(folder, _ADAPTER_NAME)):
        return _ADAPTER
    data = json_within(os.path.join(folder, _CONFIG_NAME), MODEL_CONFIG_MAX_BYTES)
    if isinstance(data, Unread):
        return _unread(_CONFIG_NAME, data)
    if not isinstance(data, dict):
        return _unread(_CONFIG_NAME, _CONFIG_SHAPE)
    if _REDIRECT_KEY in data:
        return _REDIRECT
    named = data.get(_WEIGHTS_KEY)
    return _OTHER_WEIGHTS if named is not None and named != file_name else None


def kit_folder(
    model: AiModelMetadata, model_dir: Path | None
) -> tuple[str | None, str | None]:
    """The absolute folder the kit is run on for *model*, whose file is in
    *model_dir* (``None``: a model with no local folder), then ``None``;
    else ``None`` and why it is not scanned: no folder, a format the kit
    does not read, no ``config.json`` beside it, a path the kit would read
    as another, or a folder whose scan would not be of this model's file."""
    fmt = model.format_info.model_format
    if model_dir is None:
        return None, _NO_FOLDER
    if fmt not in KIT_FORMATS:
        return None, _NOT_READ.format(format=fmt.value)
    folder = os.path.abspath(os.path.normpath(model_dir))
    # isdir and isfile follow a link and never raise: a dangling
    # config.json, or one that is a directory, is none.
    if not os.path.isdir(folder) or not os.path.isfile(
        os.path.join(folder, _CONFIG_NAME)
    ):
        return None, _NO_CONFIG
    if folder != folder.strip():
        return None, _SPACE
    file_name = model.format_info.file_name or ""
    why = _not_the_loaded_file(folder, file_name) or _other_weights(folder, file_name)
    return (folder, None) if why is None else (None, why)
