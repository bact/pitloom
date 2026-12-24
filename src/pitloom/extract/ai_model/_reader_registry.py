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

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.extract._format_only import no_reader_outcome
from pitloom.extract.ai_model.coreml import read_coreml
from pitloom.extract.ai_model.coreml_package import read_coreml_package
from pitloom.extract.ai_model.crfsuite import read_crfsuite
from pitloom.extract.ai_model.fasttext import read_fasttext
from pitloom.extract.ai_model.gguf import read_gguf
from pitloom.extract.ai_model.hdf5 import read_hdf5
from pitloom.extract.ai_model.keras import read_keras
from pitloom.extract.ai_model.numpy import read_numpy
from pitloom.extract.ai_model.onnx import read_onnx
from pitloom.extract.ai_model.pytorch import read_pytorch
from pitloom.extract.ai_model.pytorch_pt2 import read_pytorch_pt2
from pitloom.extract.ai_model.safetensors import read_safetensors
from pitloom.extract.ai_model.tflite import read_tflite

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


def _no_reader(fmt: AiModelFormat) -> Callable[[Path], AiModelMetadata]:
    """The reader of a format Pitloom recognises and has no reader for (a
    file's, or a directory's): its format-only entry, by the name of the
    file or directory, with its source outcome; it opens nothing."""

    def read(path: Path) -> AiModelMetadata:
        info = AiModelFormatInfo(model_format=fmt, file_name=path.name)
        outcome = no_reader_outcome(path.name)
        return AiModelMetadata(format_info=info, source_outcome=[outcome])

    return read


# Registry of all supported AI model formats - ordered alphabetically by name.
# Format identification metadata (extensions, magic bytes) is on AiModelFormat.
# Safetensors has no fixed magic: it uses an 8-byte LE uint64 header-size
# followed by an opening '{'; this heuristic lives in format_recognition._match_magic.
# A format of pitloom.extract.ai_model.unread_formats or of
# pitloom.extract.ai_model.directory_formats has no reader (but for a Core ML
# package): its row gives the format-only entry.
REGISTRY: tuple[FormatInfo, ...] = (
    FormatInfo(format=AiModelFormat.COREML, reader=read_coreml),
    FormatInfo(
        format=AiModelFormat.COREML_COMPILED,
        reader=_no_reader(AiModelFormat.COREML_COMPILED),
    ),
    FormatInfo(
        format=AiModelFormat.COREML_PACKAGE,
        reader=read_coreml_package,
    ),
    FormatInfo(format=AiModelFormat.CRFSUITE, reader=read_crfsuite),
    FormatInfo(format=AiModelFormat.FASTTEXT, reader=read_fasttext),
    FormatInfo(format=AiModelFormat.FLAX, reader=_no_reader(AiModelFormat.FLAX)),
    FormatInfo(format=AiModelFormat.GGUF, reader=read_gguf),
    FormatInfo(format=AiModelFormat.HDF5, reader=read_hdf5),
    FormatInfo(format=AiModelFormat.KERAS, reader=read_keras),
    FormatInfo(format=AiModelFormat.NUMPY, reader=read_numpy),
    FormatInfo(format=AiModelFormat.ONNX, reader=read_onnx),
    FormatInfo(
        format=AiModelFormat.OPENVINO, reader=_no_reader(AiModelFormat.OPENVINO)
    ),
    FormatInfo(format=AiModelFormat.ORBAX, reader=_no_reader(AiModelFormat.ORBAX)),
    FormatInfo(format=AiModelFormat.PYTORCH, reader=read_pytorch),
    FormatInfo(format=AiModelFormat.PYTORCH_PT2, reader=read_pytorch_pt2),
    FormatInfo(format=AiModelFormat.RUST_OT, reader=_no_reader(AiModelFormat.RUST_OT)),
    FormatInfo(format=AiModelFormat.SAFETENSORS, reader=read_safetensors),
    FormatInfo(
        format=AiModelFormat.TF_SAVEDMODEL,
        reader=_no_reader(AiModelFormat.TF_SAVEDMODEL),
    ),
    FormatInfo(format=AiModelFormat.TFLITE, reader=read_tflite),
)
