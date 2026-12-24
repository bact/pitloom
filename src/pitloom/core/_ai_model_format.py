# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The AI model file formats and the suffixes that name them.

See also: :mod:`pitloom.core.ai_metadata` for the model metadata
dataclasses (it re-exports the names here; import them from there).
"""

from __future__ import annotations

from enum import Enum

__all__ = ["SHARED_MODEL_SUFFIXES", "AiModelFormat", "model_file_suffixes"]


class AiModelFormat(str, Enum):
    """Supported AI model file formats.

    Attributes:
        extensions: File extensions (lowercase, with leading dot) that
            unambiguously identify this format and are used as the
            extension-fallback detection step.  Extensions shared across
            formats (e.g. ``.bin``) are omitted; those files are identified
            by magic bytes instead.
        magic: Fixed magic-byte prefix at byte offset 0, or ``None`` when
            the format has no fixed file-level signature or shares its
            signature with other formats (like ZIP-based formats).
    """

    # Declare instance attributes so static type checkers recognise them.
    extensions: tuple[str, ...]
    magic: bytes | None

    def __new__(
        cls,
        value: str,
        extensions: tuple[str, ...] = (),
        magic: bytes | None = None,
    ) -> AiModelFormat:
        obj = str.__new__(cls, value)
        obj._value_ = value  # pyrefly: ignore[missing-attribute]
        return obj  # pyrefly: ignore[bad-return]

    def __init__(
        self,
        # pylint: disable-next=unused-argument  # consumed by __new__
        value: str,
        extensions: tuple[str, ...] = (),
        magic: bytes | None = None,
    ) -> None:
        self.extensions = extensions
        self.magic = magic

    def __str__(self) -> str:
        return str(self.value)

    UNKNOWN = "unknown"
    CRFSUITE = ("crfsuite", (".crfsuite",), b"lCRF")
    FASTTEXT = ("fasttext", (".ftz",), b"\xba\x16\x4f\x2f")
    GGUF = ("gguf", (".gguf",), b"GGUF")
    HDF5 = ("hdf5", (".h5", ".hdf5"), b"\x89HDF\r\n\x1a\n")
    KERAS = ("keras", (".keras",))
    NUMPY = ("numpy", (".npy", ".npz"), b"\x93NUMPY")
    ONNX = ("onnx", (".onnx",))
    PYTORCH = ("pytorch", (".pt", ".pth"))
    PYTORCH_PT2 = ("pytorch_pt2", (".pt2",))
    SAFETENSORS = ("safetensors", (".safetensors",))
    # Its identifier is at offset 4, not 0: no magic here; its suffix
    # admits a file only with it (pitloom.extract.ai_model.reader).
    TFLITE = ("tflite", (".tflite",))
    # A protobuf, with no magic: its suffix admits a file only with the
    # leading bytes of a Model message (pitloom.extract.ai_model.reader).
    COREML = ("coreml", (".mlmodel",))
    # Recognised, with no reader (pitloom.extract.ai_model.unread_formats):
    # no extension, so a file of such a name that fails its second check is
    # no model, and a suffix filter never names it.
    FLAX = "flax"
    OPENVINO = "openvino"
    RUST_OT = "rust_ot"
    # Directories recognised (pitloom.extract.ai_model.directory_formats;
    # COREML_PACKAGE has a reader): the directory is the model; no file
    # suffix names one.
    COREML_COMPILED = "coreml_compiled"
    COREML_PACKAGE = "coreml_package"
    ORBAX = "orbax"
    TF_SAVEDMODEL = "tf_savedmodel"


# Suffixes several formats share; a file with one is a model only when its
# header proves a format.
SHARED_MODEL_SUFFIXES: frozenset[str] = frozenset({".bin", ".model"})


def model_file_suffixes() -> frozenset[str]:
    """Every suffix a model file of a supported format can have."""
    return SHARED_MODEL_SUFFIXES | {
        ext for fmt in AiModelFormat for ext in fmt.extensions
    }
