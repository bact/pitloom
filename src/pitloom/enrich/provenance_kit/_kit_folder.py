# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which model of a directory a run of the Model Provenance Kit is of.

The kit is given a directory, not a file, and its report names no file.
Kit 1.2.0 (``services/model_loader.py``, ``load_state_dict``) loads the
weights under the names it knows, the first that loads, in this order:
``model.safetensors``; the shards ``model.safetensors.index.json`` lists
in its ``weight_map`` (any name, in a subdirectory too);
``pytorch_model.bin``; the shards ``pytorch_model.bin.index.json`` lists;
and last ``transformers``' ``AutoModel`` (5.5.4, the version the kit
installs), which looks for the same four names. A weight file of another
name is never loaded, and when one of these fails to load the kit goes on
to the next without saying so.

A run's report is recorded as a claim about a file's content, so it is
recorded of one file, and only of a file the kit loads (:func:`kit_folder`):

- of the four, the directory lists exactly one, by that exact name (as
  its listing spells it: on a file system with no letter case,
  ``Model.safetensors`` is not ``model.safetensors`` here, though the kit
  may open it), and what it names is the model's file alone: the run is
  of that file;
- the one is an index that lists the model's file among other shards:
  the kit loads them as one model, so the run is of no one file;
- the model's file is not what the one names: another file of the
  directory is loaded, and this one is not scanned;
- the directory lists none of the four: the kit would load nothing, and
  is not run for it;
- it lists several: which one loaded cannot be told, and the kit is not
  run for it.

An index is read within :data:`INDEX_MAX_BYTES`, as a regular file; one
that cannot be read, or is no JSON object with a ``weight_map`` object of
file names, gives no run. A directory whose absolute path starts or ends
with white space gives none either: the kit strips the path it is given.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (its caller).
"""

from __future__ import annotations

import json
import os
import posixpath
from os import listdir
from pathlib import Path
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.internal_error import reraise_internal
from pitloom.core.path_confine import open_regular_file

__all__ = ["INDEX_MAX_BYTES", "KIT_FORMATS", "LOADED_NAMES", "kit_folder"]

#: The weight formats the kit reads (safetensors, ``torch.save``).
KIT_FORMATS: Final = frozenset({AiModelFormat.SAFETENSORS, AiModelFormat.PYTORCH})
#: The file a folder the kit reads holds.
_CONFIG_NAME: Final = "config.json"

#: What the kit loads of a directory, in the order it tries them (kit
#: 1.2.0): each weight file by its name, or each index of shards.
LOADED_NAMES: Final = (
    "model.safetensors",
    "model.safetensors.index.json",
    "pytorch_model.bin",
    "pytorch_model.bin.index.json",
)
_INDEX_SUFFIX: Final = ".index.json"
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
_SEVERAL: Final = (
    "its directory lists several of what the kit loads ({names}), and which "
    "of them loaded cannot be told"
)
_NOT_LOADED: Final = "the kit is given the directory and loads {loaded}, not this file"
_SHARDED: Final = "the kit loads it with the other shards {index} lists, as one model"
_INDEX_UNREAD: Final = "{index} of its directory cannot be read ({why})"
_INDEX_LARGE: Final = "larger than {cap} bytes"
_INDEX_SHAPE: Final = "no weight_map object of file names"


def _shards(path: str) -> frozenset[str] | str:
    """The files the index *path* lists (``weight_map`` values), each as a
    path below its directory with ``/`` separators; or why it gives none:
    it cannot be read, is over :data:`INDEX_MAX_BYTES`, is no JSON, or is
    not of that shape."""
    try:
        with open_regular_file(path) as handle:
            raw = handle.read(INDEX_MAX_BYTES + 1)
    except OSError as exc:
        return exc.strerror or "not a regular file"
    if len(raw) > INDEX_MAX_BYTES:
        return _INDEX_LARGE.format(cap=INDEX_MAX_BYTES)
    try:
        data = json.loads(raw)
    # A RecursionError: nesting too deep to parse.
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return "not JSON"
    weight_map = data.get("weight_map") if isinstance(data, dict) else None
    if not isinstance(weight_map, dict) or not weight_map:
        return _INDEX_SHAPE
    files = list(weight_map.values())
    if not all(isinstance(name, str) and name for name in files):
        return _INDEX_SHAPE
    return frozenset(posixpath.normpath(name.replace("\\", "/")) for name in files)


def _loaded(folder: str, name: str) -> tuple[str, frozenset[str]] | str:
    """What the kit loads by *name* (one of :data:`LOADED_NAMES`) of
    *folder*: how a line names it, and the files; or, for an index that
    gives no list of shards, why."""
    if not name.endswith(_INDEX_SUFFIX):
        return f"{name} of it", frozenset({name})
    files = _shards(os.path.join(folder, name))
    if isinstance(files, str):
        return _INDEX_UNREAD.format(index=name, why=files)
    return f"the files {name} lists", files


def _present(folder: str) -> list[str] | None:
    """Those of :data:`LOADED_NAMES` *folder* lists, as it spells them, each
    a regular file; ``None`` when it cannot be listed."""
    try:
        listed = set(listdir(folder))
    except OSError:
        return None
    # isfile follows a link and never raises: a dangling one, a directory
    # or a FIFO is none.
    return [
        name
        for name in LOADED_NAMES
        if name in listed and os.path.isfile(os.path.join(folder, name))
    ]


def _not_the_loaded_file(folder: str, file_name: str) -> str | None:
    """Why a run of the kit on *folder* is not recorded of its file
    *file_name*; ``None`` when it is the file the run is of (the module
    docstring's rule)."""
    present = _present(folder)
    if present is None:
        return _UNLISTABLE
    if len(present) != 1:
        return _SEVERAL.format(names=", ".join(present)) if present else _NOTHING
    loaded = _loaded(folder, present[0])
    if isinstance(loaded, str):
        return loaded
    shown, files = loaded
    if file_name not in files:
        return _NOT_LOADED.format(loaded=shown)
    if len(files) > 1:
        return _SHARDED.format(index=present[0])
    return None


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
    why = _not_the_loaded_file(folder, model.format_info.file_name or "")
    return (folder, None) if why is None else (None, why)
