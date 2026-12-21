# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The recognition of a model file's format from its leading bytes and its
name: which format, and how it was decided
(:class:`~pitloom.core.model_format_recognition.FormatRecognition`). A pure
function of the bytes, the name and whether a named file is beside it;
nothing is opened here.

See also: :mod:`pitloom.extract.ai_model.reader` (detection's public names,
each a view of :func:`recognise_model_format`),
:mod:`pitloom.extract.ai_model.unread_formats` (the formats recognised by a
rule of their own) and :mod:`pitloom.core.model_format_entry` (the claim).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.lfs_pointer import opens_lfs_pointer
from pitloom.core.model_format_recognition import (
    BY_SIGNATURE,
    BY_SUFFIX,
    PICKLE,
    ZIP_ARCHIVE,
    FormatRecognition,
)
from pitloom.extract.ai_model._header_confirm import MAGIC_CONFIRMS
from pitloom.extract.ai_model.pytorch import opens_pickle, opens_zip
from pitloom.extract.ai_model.safetensors import SAFETENSORS_FORMAT_MAX_HEADER_BYTES
from pitloom.extract.ai_model.unread_formats import (
    NEEDS_PAIR,
    RECOGNISED_BY,
    has_coreml_prefix,
    has_tflite_identifier,
    pair_name,
    recognise,
)

__all__ = ["format_from_name", "recognise_model_format"]

# Built from the AiModelFormat members.
_EXTENSION_TO_FORMAT: dict[str, AiModelFormat] = {
    ext: fmt for fmt in AiModelFormat.__members__.values() for ext in fmt.extensions
}

if TYPE_CHECKING:
    #: What a suffix's header check found: the rule that decided, and the
    #: generic container the bytes open (``None``: none checked or the
    #: format's own bytes); ``None``: the header does not admit the format.
    _Admitted = tuple[str, str | None]


def format_from_name(name: str) -> AiModelFormat:
    """The format the suffix of *name* names (case-insensitive; a file name
    or POSIX archive name), else :attr:`AiModelFormat.UNKNOWN`."""
    return _EXTENSION_TO_FORMAT.get(
        PurePosixPath(name).suffix.lower(), AiModelFormat.UNKNOWN
    )


def _match_magic(header: bytes) -> AiModelFormat:
    """The format whose fixed magic at offset 0 *header* opens with, else
    the Safetensors heuristic (no fixed magic: an 8-byte little-endian
    header size, then ``{``), else :attr:`AiModelFormat.UNKNOWN`."""
    for fmt in AiModelFormat.__members__.values():
        if fmt.magic is not None:
            n = len(fmt.magic)
            if len(header) >= n and header[:n] == fmt.magic:
                return fmt
    if len(header) >= 9:
        header_size = int.from_bytes(header[:8], byteorder="little")
        if (
            0 < header_size <= SAFETENSORS_FORMAT_MAX_HEADER_BYTES
            and header[8:9] == b"{"
        ):
            return AiModelFormat.SAFETENSORS
    return AiModelFormat.UNKNOWN


def _zip(header: bytes) -> _Admitted | None:
    """A ZIP archive (``.keras``, ``.pt2``, ``.npz``): named by the suffix."""
    return (BY_SUFFIX, ZIP_ARCHIVE) if opens_zip(header) else None


def _pytorch(header: bytes) -> _Admitted | None:
    """What ``torch.save`` writes, a ZIP archive or a protocol 2..5 pickle
    (a ``.pth`` can also be a Python path-configuration file, plain text)."""
    if opens_zip(header):
        return BY_SUFFIX, ZIP_ARCHIVE
    return (BY_SUFFIX, PICKLE) if opens_pickle(header) else None


def _any(_header: bytes) -> _Admitted | None:
    """A suffix whose format has no signature at offset 0: the name alone."""
    return BY_SUFFIX, None


def _signature(check: Callable[[bytes], bool]) -> Callable[[bytes], _Admitted | None]:
    """A suffix that admits a file only with the format's own bytes."""
    return lambda header: (BY_SIGNATURE, None) if check(header) else None


# Suffix -> whether a non-empty header without a magic match still admits the
# format, and how. A suffix absent here (``.gguf``, ``.ftz``, ``.npy``,
# ``.safetensors``) needs its magic (or the Safetensors heuristic). ONNX
# (protobuf) has no signature; HDF5 may start with a userblock, which moves
# its signature to 512, 1024, ... bytes.
_EXTENSION_ADMITS: dict[str, Callable[[bytes], _Admitted | None]] = {
    ".keras": _zip,
    ".pt2": _zip,
    ".npz": _zip,
    ".pt": _pytorch,
    ".pth": _pytorch,
    ".onnx": _any,
    ".h5": _any,
    ".hdf5": _any,
    ".tflite": _signature(has_tflite_identifier),
    ".mlmodel": _signature(has_coreml_prefix),
}


def _by_magic(header: bytes, name: str) -> FormatRecognition | None:
    """The format *header*'s magic shows, confirmed off its own suffix
    when the magic is printable (:data:`MAGIC_CONFIRMS`); under that suffix
    an unconfirmed one stands, the name needed too."""
    fmt = _match_magic(header)
    if fmt == AiModelFormat.UNKNOWN:
        return None
    confirms = MAGIC_CONFIRMS.get(fmt)
    unconfirmed = confirms is not None and not confirms(header)
    own_suffix = format_from_name(name) == fmt
    if unconfirmed and not own_suffix:
        return None
    return FormatRecognition(fmt, BY_SIGNATURE, name_needed=unconfirmed)


def recognise_model_format(
    header: bytes, name: str, *, sibling: Callable[[str], bool] | None = None
) -> FormatRecognition | None:
    """The format of the file named *name* that opens with *header*, and how
    it was decided; ``None`` when it is no model of a recognised format
    (the rules: :func:`~pitloom.extract.ai_model.reader.
    detect_ai_model_format_from_header`). *sibling* says whether a file of
    a given name is beside it (an OpenVINO IR needs its ``.bin``)."""
    if opens_lfs_pointer(header):
        return None
    found = _by_magic(header, name)
    if found is not None or not header:
        return found
    suffix = PurePosixPath(name).suffix.lower()
    if suffix not in _EXTENSION_TO_FORMAT:  # a read format's suffix decides
        fmt = recognise(header, name)
        if fmt is not None and (
            fmt not in NEEDS_PAIR or (sibling is not None and sibling(pair_name(name)))
        ):
            return RECOGNISED_BY[fmt]
    admits = _EXTENSION_ADMITS.get(suffix)
    admitted = None if admits is None else admits(header)
    if admitted is None:
        return None
    rule, container = admitted
    fmt = format_from_name(name)
    # A signature checked under its suffix only, unless a rule of its own
    # tells the format under any name (TensorFlow Lite).
    name_needed = rule == BY_SIGNATURE and fmt not in RECOGNISED_BY
    return FormatRecognition(fmt, rule, container, name_needed=name_needed)
