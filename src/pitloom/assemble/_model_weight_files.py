# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whether two model files of the same bytes are one model: their weights can
be in other files beside them.

See also: :mod:`pitloom.assemble._model_in_project` (the caller).
"""

from __future__ import annotations

import filecmp
import itertools
import re
from collections.abc import Iterator
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Final

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.extract.ai_model.onnx_external import external_data_files
from pitloom.extract.ai_model.unread_formats import NEEDS_PAIR, pair_name

__all__ = ["same_weights"]

#: A file of a model split over several, as the Hugging Face libraries and
#: gguf-split name each: ``model-00001-of-00002.safetensors``.
_SHARD: Final = re.compile(r"(?s)(.*-)([0-9]{5})(-of-([0-9]{5}).*)")


def _shards(name: str) -> Iterator[str]:
    """The names of the other files of the model that the file *name* is a
    part of by its name."""
    match = _SHARD.fullmatch(name)
    if match is None:
        return
    before, own, after, total = match.groups()
    for number in range(1, int(total) + 1):
        if number != int(own):
            yield f"{before}{number:05d}{after}"


def _weight_files(path: Path, fmt: AiModelFormat) -> Iterator[str]:
    """The names, from the folder of the model file at *path*, of *fmt*, of
    the other files that hold its weights."""
    if fmt in NEEDS_PAIR:
        yield pair_name(path.name)
    if fmt == AiModelFormat.ONNX:
        yield from external_data_files(path)
    yield from _shards(path.name)


def _is_below(name: str) -> bool:
    """Whether *name* is a path below a folder on every system."""
    windows = PureWindowsPath(name)
    parts = {*PurePosixPath(name).parts, *windows.parts}
    return not (name.startswith("/") or windows.anchor or ".." in parts)


def _same_file(first: Path, second: Path) -> bool:
    try:
        return filecmp.cmp(first, second, shallow=False)
    except (OSError, ValueError):  # ValueError: no file name (a NUL)
        return False


def same_weights(first: Path, second: Path, fmt: AiModelFormat) -> bool:
    """Whether the other files that hold the weights of the model files
    *first* and *second*, of *fmt* and the same bytes, are the same too. Not
    when one of them is missing, cannot be read or is outside the model's
    folder: nothing shows that it is."""
    names = (_weight_files(path, fmt) for path in (first, second))
    return all(
        ours is not None
        and theirs is not None
        and _is_below(theirs)
        and _same_file(first.parent / ours, second.parent / theirs)
        for ours, theirs in itertools.zip_longest(*names)
    )
