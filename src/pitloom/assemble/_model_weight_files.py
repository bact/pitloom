# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether two model files of the same bytes are one model: their weights can
be in other files beside them.

See also: :mod:`pitloom.assemble._model_in_project` (the caller).
"""

from __future__ import annotations

import itertools
import os
import re
from collections.abc import Iterator
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.file_hash import sha256_digest
from pitloom.extract.ai_model.onnx_external import external_data_files
from pitloom.extract.ai_model.unread_formats import NEEDS_PAIR, pair_name

__all__ = ["same_weights"]

#: A file of a model split over several, as the Hugging Face libraries and
#: gguf-split name each: ``model-00001-of-00002.safetensors``.
_SHARD: Final = re.compile(r"(?s)(.*-)([0-9]{1,9})(-of-([0-9]{1,9}).*)")


def _shards(name: str) -> Iterator[str]:
    """The names of the other files of the model that the file *name* is a
    part of by its name."""
    match = _SHARD.fullmatch(name)
    if match is None:
        return
    before, own, after, total = match.groups()
    for number in range(1, int(total) + 1):
        if number != int(own):
            yield f"{before}{number:0{len(own)}d}{after}"


def _beside(name: str, fmt: AiModelFormat) -> Iterator[str]:
    """The names of the files that hold weights of the model file *name*, of
    *fmt*, beside it, by its name."""
    if fmt in NEEDS_PAIR:
        yield pair_name(name)
    yield from _shards(name)


def _is_below(name: str) -> bool:
    """Whether *name* is a path below a folder on every system."""
    windows = PureWindowsPath(name)
    parts = {*PurePosixPath(name).parts, *windows.parts}
    return not (name.startswith("/") or windows.anchor or ".." in parts)


def _same_file(first: Path, second: Path) -> bool:
    if not (os.path.isfile(first) and os.path.isfile(second)):
        return False
    try:
        return sha256_digest(first) == sha256_digest(second)
    except OSError:
        return False


def same_weights(first: Path, second: Path, fmt: AiModelFormat) -> bool:
    """Whether the other files that hold the weights of the model files
    *first* and *second*, of *fmt* and the same bytes, are the same too: the
    weights file of a pair, the external data an ONNX model states, the other
    shards by their names. Not when one of them is missing, cannot be read or is
    outside the model's folder, or the model cannot be parsed for them: nothing
    shows that it is."""
    stated = external_data_files(first) if fmt == AiModelFormat.ONNX else []
    if stated is None or not all(map(_is_below, stated)):
        return False
    pairs = itertools.chain(
        zip(stated, stated, strict=True),
        itertools.zip_longest(_beside(first.name, fmt), _beside(second.name, fmt)),
    )
    return all(
        ours is not None
        and theirs is not None
        and _same_file(first.parent / ours, second.parent / theirs)
        for ours, theirs in pairs
    )
