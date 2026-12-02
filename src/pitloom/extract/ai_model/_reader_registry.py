# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The reader of each AI model format.

See also: :mod:`pitloom.extract.ai_model.reader` for format detection and
the dispatch over :data:`REGISTRY` (it re-exports the names here).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.extract.ai_model.crfsuite import read_crfsuite
from pitloom.extract.ai_model.directory_formats import directory_reader_for
from pitloom.extract.ai_model.fasttext import read_fasttext
from pitloom.extract.ai_model.gguf import read_gguf
from pitloom.extract.ai_model.hdf5 import read_hdf5
from pitloom.extract.ai_model.keras import read_keras
from pitloom.extract.ai_model.numpy import read_numpy
from pitloom.extract.ai_model.onnx import read_onnx
from pitloom.extract.ai_model.pytorch import read_pytorch
from pitloom.extract.ai_model.pytorch_pt2 import read_pytorch_pt2
from pitloom.extract.ai_model.safetensors import read_safetensors
from pitloom.extract.ai_model.sidecar_only import reader_for

__all__ = ["REGISTRY", "FormatInfo"]


@dataclass(frozen=True)
class FormatInfo:
    """Associates an :class:`AiModelFormat` with its metadata reader function.

    Format identification metadata (extensions, magic bytes) lives on the
    :class:`AiModelFormat` enum member itself.  :class:`FormatInfo` only
    registers the reader/extractor for a given format.

    Attributes:
        format: The :class:`~pitloom.core.ai_metadata.AiModelFormat` value.
        reader: Callable that extracts :class:`AiModelMetadata` from a file
            of this format, or ``None`` if no reader is registered.
    """

    format: AiModelFormat
    reader: Callable[[Path], AiModelMetadata] | None = None


# Registry of all supported AI model formats - ordered alphabetically by name.
# Format identification metadata (extensions, magic bytes) is on AiModelFormat.
# Safetensors has no fixed magic: it uses an 8-byte LE uint64 header-size
# followed by an opening '{'; this heuristic lives in _match_magic.
# The formats of pitloom.extract.ai_model.sidecar_only and of
# pitloom.extract.ai_model.directory_formats (a directory) are recognised, not
# read: their "reader" lists the format and what no reader can state.
REGISTRY: tuple[FormatInfo, ...] = (
    FormatInfo(format=AiModelFormat.COREML, reader=reader_for(AiModelFormat.COREML)),
    FormatInfo(
        format=AiModelFormat.COREML_COMPILED,
        reader=directory_reader_for(AiModelFormat.COREML_COMPILED),
    ),
    FormatInfo(
        format=AiModelFormat.COREML_PACKAGE,
        reader=directory_reader_for(AiModelFormat.COREML_PACKAGE),
    ),
    FormatInfo(format=AiModelFormat.CRFSUITE, reader=read_crfsuite),
    FormatInfo(format=AiModelFormat.FASTTEXT, reader=read_fasttext),
    FormatInfo(format=AiModelFormat.FLAX, reader=reader_for(AiModelFormat.FLAX)),
    FormatInfo(format=AiModelFormat.GGUF, reader=read_gguf),
    FormatInfo(format=AiModelFormat.HDF5, reader=read_hdf5),
    FormatInfo(format=AiModelFormat.KERAS, reader=read_keras),
    FormatInfo(format=AiModelFormat.NUMPY, reader=read_numpy),
    FormatInfo(format=AiModelFormat.ONNX, reader=read_onnx),
    FormatInfo(
        format=AiModelFormat.ORBAX, reader=directory_reader_for(AiModelFormat.ORBAX)
    ),
    FormatInfo(
        format=AiModelFormat.OPENVINO, reader=reader_for(AiModelFormat.OPENVINO)
    ),
    FormatInfo(format=AiModelFormat.PYTORCH, reader=read_pytorch),
    FormatInfo(format=AiModelFormat.PYTORCH_PT2, reader=read_pytorch_pt2),
    FormatInfo(format=AiModelFormat.RUST_OT, reader=reader_for(AiModelFormat.RUST_OT)),
    FormatInfo(format=AiModelFormat.SAFETENSORS, reader=read_safetensors),
    FormatInfo(
        format=AiModelFormat.TF_SAVEDMODEL,
        reader=directory_reader_for(AiModelFormat.TF_SAVEDMODEL),
    ),
    FormatInfo(format=AiModelFormat.TFLITE, reader=reader_for(AiModelFormat.TFLITE)),
)
