# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Format detection and reader dispatch for AI model files.

Supports Core ML ``.mlmodel``, CRFsuite, fastText, GGUF, HDF5, Keras,
NumPy, ONNX, PyTorch, PyTorch PT2, Safetensors and TensorFlow Lite (Core ML
and TensorFlow Lite recognised by
:mod:`pitloom.extract.ai_model.sidecar_only`) formats, and recognises
(without reading) Flax, OpenVINO IR and ``rust_model.ot``.

Some formats require optional dependencies to read metadata:

    pip install pitloom[ai]          # for all model formats
    pip install pitloom[fasttext]    # for fastText support
    pip install pitloom[gguf]        # for GGUF support
    pip install pitloom[hdf5]        # for HDF5 support
    pip install pitloom[numpy]       # for NumPy support
    pip install pitloom[onnx]        # for ONNX support
    pip install pitloom[pytorch]     # for PyTorch support
    pip install pitloom[safetensors] # for Safetensors support
"""

from __future__ import annotations

import os
import stat
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import NoReturn

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.lfs_pointer import (
    LFS_OPENING_BYTES,
    opens_lfs_pointer,
    refuse_named_pointer,
)
from pitloom.extract.ai_model.coreml import read_coreml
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
from pitloom.extract.ai_model.safetensors import (
    SAFETENSORS_FORMAT_MAX_HEADER_BYTES,
    read_safetensors,
)
from pitloom.extract.ai_model.sidecar_only import (
    NEEDS_PAIR,
    PREFIX_BYTES,
    beside,
    pair_name,
    reader_for,
    recognise,
)
from pitloom.extract.ai_model.tflite import read_tflite
from pitloom.messages import (
    CodedValueError,
)
from pitloom.messages.models import (
    EMPTY_LINE,
    LFS_POINTER_MALFORMED,
    MODEL_WRONG_FORMAT,
    NOT_A_MODEL_LINE,
)
from pitloom.messages.targets import MODEL_FILE_KIND, input_not_found

__all__ = [
    "AiModelFormat",
    "AiModelMetadata",
    "FormatInfo",
    "REGISTRY",
    "NOT_A_MODEL_MESSAGE",
    "NotAModel",
    "SNIFF_BYTES",
    "contradicted_format",
    "detect_ai_model_format",
    "detect_ai_model_format_from_header",
    "detect_ai_model_format_from_name",
    "LFS_POINTER_REASON",
    "is_git_lfs_pointer",
    "not_a_model_reason",
    "refusal_error",
    "refusal_reason",
    "read_ai_model",
    "read_ai_model_header",
]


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
# The formats of pitloom.extract.ai_model.sidecar_only (but Core ML and
# TensorFlow Lite, recognised there and read by their own readers) and of
# pitloom.extract.ai_model.directory_formats (a directory) are recognised, not
# read: their "reader" lists the format and what no reader can state.
REGISTRY: tuple[FormatInfo, ...] = (
    FormatInfo(format=AiModelFormat.COREML, reader=read_coreml),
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
    FormatInfo(format=AiModelFormat.TFLITE, reader=read_tflite),
)

# Number of bytes needed to run all header checks: the longest Git LFS
# opening line; the magic checks (8-byte HDF5 + 1 for Safetensors) need fewer;
# the OpenVINO IR check scans the prologue of an XML text.
SNIFF_BYTES: int = max(LFS_OPENING_BYTES, PREFIX_BYTES)

# Derived lookups - built from AiModelFormat enum members and REGISTRY.
_EXTENSION_TO_FORMAT: dict[str, AiModelFormat] = {
    ext: fmt for fmt in AiModelFormat.__members__.values() for ext in fmt.extensions
}
# What ``torch.save`` writes: a ZIP local header, or (legacy) a pickle opening
# with the PROTO opcode and protocol 2..5. An archive with no member (an empty
# ``np.savez``) opens with the end-of-central-directory record instead.
_ZIP_SIGNATURES = (b"PK\x03\x04", b"PK\x05\x06")
_PICKLE_PROTO_OPCODE = 0x80
_PICKLE_PROTOCOLS = range(2, 6)
_READERS: dict[AiModelFormat, Callable[[Path], AiModelMetadata]] = {
    info.format: info.reader for info in REGISTRY if info.reader is not None
}


def _match_magic(header: bytes) -> AiModelFormat:
    """Match *header* bytes against known magic signatures.

    Checks fixed prefixes from :class:`AiModelFormat` members first, then
    applies the Safetensors heuristic (no fixed magic).

    Args:
        header: The first :data:`SNIFF_BYTES` bytes of a file.

    Returns:
        Detected :class:`AiModelFormat`, or :attr:`AiModelFormat.UNKNOWN`.
    """
    for fmt in AiModelFormat.__members__.values():
        if fmt.magic is not None:
            n = len(fmt.magic)
            if len(header) >= n and header[:n] == fmt.magic:
                return fmt

    # Safetensors: 8-byte LE uint64 header size, then JSON opening brace.
    if len(header) >= 9:
        header_size = int.from_bytes(header[:8], byteorder="little")
        if (
            0 < header_size <= SAFETENSORS_FORMAT_MAX_HEADER_BYTES
            and header[8:9] == b"{"
        ):
            return AiModelFormat.SAFETENSORS

    return AiModelFormat.UNKNOWN


def _is_zip(header: bytes) -> bool:
    """Whether *header* opens a ZIP archive."""
    return header[:4] in _ZIP_SIGNATURES


def is_git_lfs_pointer(header: bytes) -> bool:
    """Whether *header* opens a Git LFS pointer: text standing in for a file
    not fetched, never a model whatever its suffix. The ``version`` line must
    be complete (``/spec/v1x`` is not one); see
    :func:`pitloom.core.lfs_pointer.opens_lfs_pointer`."""
    return opens_lfs_pointer(header)


def _looks_like_pytorch(header: bytes) -> bool:
    """Whether *header* opens a ZIP archive or a protocol 2..5 pickle.

    A ``.pth`` can also be a Python path-configuration file (plain text).
    """
    return _is_zip(header) or (
        len(header) >= 2
        and header[0] == _PICKLE_PROTO_OPCODE
        and header[1] in _PICKLE_PROTOCOLS
    )


def _any(_header: bytes) -> bool:
    """A suffix whose format has no signature at offset 0."""
    return True


# Suffix -> whether a non-empty header without a magic match still admits the
# format. A suffix absent here (``.gguf``, ``.ftz``, ``.npy``,
# ``.safetensors``) needs its magic (or the Safetensors heuristic in
# _match_magic). ONNX (protobuf) has no signature; HDF5 may start with a
# userblock, which moves its signature to 512, 1024, ... bytes.
_EXTENSION_ADMITS: dict[str, Callable[[bytes], bool]] = {
    ".keras": _is_zip,
    ".pt2": _is_zip,
    ".npz": _is_zip,
    ".pt": _looks_like_pytorch,
    ".pth": _looks_like_pytorch,
    ".onnx": _any,
    ".h5": _any,
    ".hdf5": _any,
}


def read_ai_model_header(model_path: Path) -> bytes:
    """Return the first :data:`SNIFF_BYTES` bytes of *model_path*.

    Returns ``b""`` when *model_path* is absent or not a regular file (a
    FIFO is not opened: the open would wait for a writer).

    Raises:
        OSError: The file exists but cannot be read (e.g. ``PermissionError``,
            including a denied parent directory). Absence is not an error;
            this is.
    """
    try:
        if not stat.S_ISREG(os.stat(model_path).st_mode):
            return b""
        with model_path.open("rb") as fh:
            return fh.read(SNIFF_BYTES)
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError):
        return b""
    except PermissionError:
        # Windows raises this for a directory; that is absence, not denial.
        if os.path.isdir(model_path):
            return b""
        raise


def detect_ai_model_format_from_name(name: str) -> AiModelFormat:
    """Detect a model format from the suffix of *name* alone.

    For a file whose bytes cannot be read. Case-insensitive; *name* is a file
    name or POSIX archive name, and only its suffix is used.
    """
    return _EXTENSION_TO_FORMAT.get(
        PurePosixPath(name).suffix.lower(), AiModelFormat.UNKNOWN
    )


def detect_ai_model_format_from_header(
    header: bytes, name: str, *, sibling: Callable[[str], bool] | None = None
) -> AiModelFormat:
    """Detect a model format from its leading bytes and its file name.

    A file is a model of the format its header proves, or of the format its
    suffix names when the header does not contradict it. In order:

    1. **Magic bytes** - match *header* against known signatures from
       :class:`AiModelFormat` members.  This is reliable even when the file
       extension is wrong or absent.
    2. **File extension** - a case-insensitive suffix lookup of *name*,
       admitted by a header check per suffix: ZIP formats (``.keras``,
       ``.pt2``, ``.npz``) need a ZIP header, PyTorch (``.pt``, ``.pth``) a
       ZIP header or a protocol 2..5 pickle (``.pth`` is also the suffix of
       Python path-configuration files), ONNX and HDF5 any non-empty header
       (no signature at offset 0). A suffix whose format has a magic
       (GGUF, fastText ``.ftz``, NumPy ``.npy``, Safetensors) is not a
       model without it: a Git LFS pointer is text.
    3. **Recognised, not read** - between the two, and only for a name
       whose suffix names no format Pitloom reads (``x.onnx`` with ``TFL3``
       at offset 4 is decided by step 2, an ONNX model whose read fails):
       a file of a format of
       :mod:`pitloom.extract.ai_model.sidecar_only` (TensorFlow Lite, Flax,
       Core ML, OpenVINO IR, ``rust_model.ot``) by its leading bytes and
       name: TensorFlow Lite by its magic alone, whatever else its name;
       Flax and ``rust_model.ot`` by their exact names, Core ML by its
       ``.mlmodel`` suffix and OpenVINO IR by its ``.xml`` suffix (and the
       ``.bin`` beside it), each also by its bytes; no name admits a file
       alone.

    An empty *header* (an absent, empty or non-regular file) and a Git LFS
    pointer (see :func:`is_git_lfs_pointer`) are never a model, whatever the
    suffix.

    Args:
        header: Up to :data:`SNIFF_BYTES` leading bytes of the file.
        name: A file name or POSIX archive name; its suffix, and for a
            recognised, not read format its name.
        sibling: Whether a file of a given name is beside the file (an
            OpenVINO IR needs its ``.bin``: without this, none is found, so
            such an ``.xml`` is no model).

    Returns:
        Detected :class:`AiModelFormat`, or :attr:`AiModelFormat.UNKNOWN`.
    """
    if is_git_lfs_pointer(header):
        return AiModelFormat.UNKNOWN
    fmt = _match_magic(header)
    if fmt != AiModelFormat.UNKNOWN or not header:
        return fmt
    suffix = PurePosixPath(name).suffix.lower()
    if suffix not in _EXTENSION_TO_FORMAT:  # a read format's suffix decides
        recognised = recognise(header, name)
        if recognised is not None and (
            recognised not in NEEDS_PAIR
            or (sibling is not None and sibling(pair_name(name)))
        ):
            return recognised
    admits = _EXTENSION_ADMITS.get(suffix)
    if admits is not None and admits(header):
        return detect_ai_model_format_from_name(name)
    return AiModelFormat.UNKNOWN


def contradicted_format(header: bytes, name: str) -> AiModelFormat | None:
    """The format the suffix of *name* names when *header* contradicts it.

    ``None`` when the header is empty, the suffix names no format, the file
    is a model (of any format), or the suffix has a legitimate non-model use
    (``.pt``, ``.pth``: path-configuration text), unless the header is a Git
    LFS pointer, which no suffix excuses. For a pointer named ``x.gguf``,
    ``GGUF``.
    """
    named = detect_ai_model_format_from_name(name)
    if not header or named == AiModelFormat.UNKNOWN:
        return None
    if is_git_lfs_pointer(header):
        return named
    if (
        named == AiModelFormat.PYTORCH
        or detect_ai_model_format_from_header(header, name) != AiModelFormat.UNKNOWN
    ):
        return None
    return named


#: What a refused file with no more specific reason is said to be.
NOT_A_MODEL_MESSAGE = "not an AI model file of a supported format"


#: The reason :func:`not_a_model_reason` gives for a pointer.
LFS_POINTER_REASON = "header is a Git LFS pointer"

#: The reason :func:`refusal_reason` gives for an empty file.
EMPTY_REASON = "file is empty"


def _header_is_not(named: AiModelFormat) -> str:
    """The reason for a header that is not the *named* format's."""
    return f"header is not {named}"


def not_a_model_reason(header: bytes, name: str) -> str | None:
    """Why *header* and the suffix of *name* make the file not a model, when
    they contradict each other: ``header is a Git LFS pointer`` or ``header
    is not <format>``; ``None`` otherwise (see :func:`contradicted_format`)."""
    if is_git_lfs_pointer(header):
        return LFS_POINTER_REASON
    named = contradicted_format(header, name)
    return None if named is None else _header_is_not(named)


def refusal_reason(header: bytes, name: str, *, is_file: bool) -> str | None:
    """Why a file is not read as a model, in the words every surface uses: the
    reason of :func:`not_a_model_reason`, or ``file is empty`` for an empty
    regular file whose suffix names a format; ``None`` when there is no
    specific reason (the caller words that)."""
    reason = not_a_model_reason(header, name)
    if reason is None and is_file and not header:
        if detect_ai_model_format_from_name(name) != AiModelFormat.UNKNOWN:
            reason = EMPTY_REASON
    return reason


def refusal_error(
    path: str | os.PathLike[str], named: AiModelFormat | None, reason: str | None
) -> CodedValueError:
    """The error a surface naming the file at *path* on its own raises when
    it is not a model, *reason* being :func:`refusal_reason`'s and *named*
    the format its suffix names (:func:`contradicted_format`): the
    ``model-wrong-format`` line saying the header is not *named*, the file
    is empty, or it is no model of a supported format (any other reason);
    ``lfs-pointer-malformed`` for a Git LFS pointer
    :func:`~pitloom.core.lfs_pointer.refuse_named_pointer` could not read
    again (it changed between the reads)."""
    if named is not None and reason == _header_is_not(named):
        return CodedValueError(MODEL_WRONG_FORMAT, path=path, format=named)
    if reason == EMPTY_REASON:
        return CodedValueError(MODEL_WRONG_FORMAT, line=EMPTY_LINE, path=path)
    if reason == LFS_POINTER_REASON:
        return CodedValueError(LFS_POINTER_MALFORMED, path=path)
    return CodedValueError(MODEL_WRONG_FORMAT, line=NOT_A_MODEL_LINE, path=path)


class NotAModel(Exception):
    """Raised by ``pitloom.extract.scanner.read_model_candidate`` for a file
    that is not a model.

    Attributes:
        model_format: The format the file's suffix names when its header
            contradicts it (a Git LFS pointer named ``x.gguf``); ``None``
            when the suffix names none (a pointer named ``x.bin``) or the
            file is simply not a model.
        reason: ``header is not <model_format>`` or ``header is a Git LFS
            pointer`` (:func:`not_a_model_reason`),
            which merit a warning; ``None`` for a file that is empty, absent or
            of an unknown format, which does not.
        message: The text of the exception: :func:`refusal_reason`, else
            ``not an AI model file of a supported format``. A surface naming
            the file on its own refuses it with :func:`refusal_error`
            (``model-wrong-format``), a Git LFS pointer in the catalogue's
            words (:func:`~pitloom.core.lfs_pointer.refuse_named_pointer`); a
            scan warns of a header that is another format's
            (:data:`~pitloom.messages.models.MODEL_WRONG_FORMAT`) and of a malformed
            pointer (:data:`~pitloom.messages.models.LFS_POINTER_MALFORMED`).
    """

    def __init__(
        self,
        model_format: AiModelFormat | None = None,
        reason: str | None = None,
        message: str | None = None,
    ) -> None:
        self.model_format = model_format
        self.reason = reason
        super().__init__(message or reason or NOT_A_MODEL_MESSAGE)


def detect_ai_model_format(model_path: Path) -> AiModelFormat:
    """Detect the format of an AI model file.

    Magic bytes first, then the file extension; see
    :func:`detect_ai_model_format_from_header`. Never raises on an
    unreadable file: a file that is absent, not a regular file or cannot be
    read falls back to the extension alone, as ``read_ai_model`` reports
    absence itself.
    """
    try:
        header = read_ai_model_header(model_path)
    except OSError:
        return detect_ai_model_format_from_name(model_path.name)
    if not header and not os.path.isfile(model_path):
        return detect_ai_model_format_from_name(model_path.name)
    return detect_ai_model_format_from_header(
        header, model_path.name, sibling=beside(model_path)
    )


def read_ai_model(
    model_path: Path, *, model_format: AiModelFormat | None = None
) -> AiModelMetadata:
    """Extract metadata from an AI model file, dispatching by format.

    Args:
        model_path: Path to the model file.
        model_format: Format decided by the caller (e.g. from a header already
            read); ``None`` detects it from *model_path*.

    Returns:
        AiModelMetadata populated with available fields.

    Raises:
        pitloom.messages.CodedFileNotFoundError: If the model file does not
            exist (``input-not-found``).
        ValueError: The file cannot be parsed; a
            :class:`~pitloom.messages.CodedValueError` when it is no model of
            a supported format (``model-wrong-format``, the words ``loom
            model`` uses) or opens like a Git LFS pointer (``lfs-pointer``,
            ``lfs-pointer-malformed``).
        ImportError: If the format's optional library is not installed
            (``library-missing``).
        pitloom.extract.ai_model.limits.ModelLimitExceeded: The file is over
            a bound.
    """
    if not model_path.exists():
        raise input_not_found(MODEL_FILE_KIND, model_path)
    if not os.path.isfile(model_path):
        raise refusal_error(model_path, None, None)

    if model_format is None:
        model_format = detect_ai_model_format(model_path)
    reader = _READERS.get(model_format)
    if reader is None:
        _refuse_unsupported(model_path)
    return reader(model_path)


def _refuse_unsupported(model_path: Path) -> NoReturn:
    """Refuse *model_path*, which no reader reads, in the words every surface
    naming a file on its own uses (:func:`refusal_error`); a file that opens
    like a Git LFS pointer as ``loom model`` refuses it
    (:func:`~pitloom.core.lfs_pointer.refuse_named_pointer`).

    Raises:
        pitloom.messages.CodedValueError: Always.
    """
    try:
        header = read_ai_model_header(model_path)
    except OSError:
        header = b""
    reason = refusal_reason(header, model_path.name, is_file=True)
    if reason == LFS_POINTER_REASON:
        refuse_named_pointer(model_path)
    raise refusal_error(
        model_path, contradicted_format(header, model_path.name), reason
    )
