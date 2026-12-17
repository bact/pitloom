# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which model of a directory a run of the Model Provenance Kit is of.

The kit is given a directory, not a file, and its report names no file.
Kit 1.2.0 (``services/model_loader.py``, ``load_state_dict``) loads the
weights under the names it knows, the first that loads: ``model.safetensors``;
the shards ``model.safetensors.index.json`` lists; ``pytorch_model.bin``, or
the shards ``pytorch_model.bin.index.json`` lists; and last whatever
``transformers``' ``AutoModel`` finds. A weight file of another name is
never what it scans, and when the first name fails to load it goes on to
the next without saying so.

A run's report is recorded as a claim about a file's content, so it is
recorded of one file, and only where the file loaded can be told
(:func:`kit_folder`):

- the directory holds exactly one of those four names, and it is a
  weight file (``model.safetensors`` or ``pytorch_model.bin``): the run is
  of that file, and of no other model of the directory;
- else (none of the names, more than one, or an index of shards): the run
  is of the model's file when the directory holds no other weight file of
  a format the kit reads; with another one there, the file loaded cannot
  be told from the names, and the kit is not run for the directory.

Another weight file is told by its name's suffix alone, nothing of it
read: one the scan of a project takes for safetensors or PyTorch
(:func:`pitloom.extract.ai_model.reader.detect_ai_model_format_from_name`),
or ``.bin``, which the kit loads (``pytorch_model.bin``, its shards) and
that scan tells by its bytes only. A ``.bin`` that holds no weights
(``training_args.bin``) so counts as one: the kit is then run less often,
never recorded of the wrong file.

See also: :mod:`pitloom.enrich.provenance_kit._runner` (its caller).
"""

from __future__ import annotations

import os
from os import scandir
from pathlib import Path
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata

__all__ = ["KIT_FORMATS", "LOADED_NAMES", "kit_folder"]

#: The weight formats the kit reads (safetensors, ``torch.save``).
KIT_FORMATS: Final = frozenset({AiModelFormat.SAFETENSORS, AiModelFormat.PYTORCH})
#: The file a folder the kit reads holds.
_CONFIG_NAME: Final = "config.json"

#: The weight files the kit loads by name, and the shard indexes it reads,
#: in the order it tries them (kit 1.2.0).
LOADED_NAMES: Final = ("model.safetensors", "pytorch_model.bin")
_INDEX_NAMES: Final = (
    "model.safetensors.index.json",
    "pytorch_model.bin.index.json",
)
#: The suffix of weights the kit loads that no suffix rule of the project
#: scan takes for a model.
_BIN_SUFFIX: Final = ".bin"

#: Why a model is not scanned.
_NO_FOLDER: Final = "it has no local directory (the kit reads a model directory)"
_NOT_READ: Final = "the kit reads safetensors and PyTorch weights only, not {format}"
_NO_CONFIG: Final = (
    "no config.json beside the model file (the kit reads a Hugging Face-style "
    "directory)"
)
_NOT_LOADED: Final = (
    "the kit is given the directory and loads {loaded} of it, not this file"
)
_SEVERAL: Final = (
    "its directory holds several weight files, and which of them the kit "
    "loads cannot be told from their names"
)
_UNLISTABLE: Final = (
    "its directory cannot be listed, so the file the kit loads cannot be told"
)


def _named_file(folder: str, name: str) -> bool:
    """Whether *folder* holds the file *name* (a link followed); never
    raises."""
    return os.path.isfile(os.path.join(folder, name))


def _other_weights(folder: str, file_name: str) -> str | None:
    """Why the file the kit loads of *folder* cannot be told when no name
    tells it: another weight file than *file_name* of a format the kit
    reads is there, or the directory cannot be listed; ``None`` when
    *file_name* is the only one. Stops at the first other one."""
    # Imported here: pitloom.extract.ai_model loads
    # pitloom.extract.dataset.card, which imports pitloom.enrich (a
    # top-level import fails both orders).
    # pylint: disable-next=import-outside-toplevel
    from pitloom.extract.ai_model.reader import detect_ai_model_format_from_name

    try:
        with scandir(folder) as entries:
            for entry in entries:
                if entry.name == file_name:
                    continue
                weights = (
                    entry.name.lower().endswith(_BIN_SUFFIX)
                    or detect_ai_model_format_from_name(entry.name) in KIT_FORMATS
                )
                if weights and entry.is_file():
                    return _SEVERAL
    except OSError:
        return _UNLISTABLE
    return None


def _not_the_loaded_file(folder: str, file_name: str) -> str | None:
    """Why a run of the kit on *folder* is not recorded of its file
    *file_name*; ``None`` when it is the file the run is of (the module
    docstring's rule)."""
    named = [name for name in LOADED_NAMES if _named_file(folder, name)]
    indexed = any(_named_file(folder, name) for name in _INDEX_NAMES)
    if len(named) == 1 and not indexed:
        # normcase: Windows spells one file in any letter case.
        if os.path.normcase(file_name) == named[0]:
            return None
        return _NOT_LOADED.format(loaded=named[0])
    return _other_weights(folder, file_name)


def kit_folder(
    model: AiModelMetadata, model_dir: Path | None
) -> tuple[str | None, str | None]:
    """The absolute folder the kit is run on for *model*, whose file is in
    *model_dir* (``None``: a model with no local folder), then ``None``;
    else ``None`` and why it is not scanned: no folder, a format the kit
    does not read, no ``config.json`` beside it, or a folder whose scan
    would not be of this model's file."""
    fmt = model.format_info.model_format
    if model_dir is None:
        return None, _NO_FOLDER
    if fmt not in KIT_FORMATS:
        return None, _NOT_READ.format(format=fmt.value)
    folder = os.path.abspath(os.path.normpath(model_dir))
    # isdir and isfile follow a link and never raise: a dangling
    # config.json, or one that is a directory, is none.
    if not os.path.isdir(folder) or not _named_file(folder, _CONFIG_NAME):
        return None, _NO_CONFIG
    why = _not_the_loaded_file(folder, model.format_info.file_name or "")
    return (folder, None) if why is None else (None, why)
