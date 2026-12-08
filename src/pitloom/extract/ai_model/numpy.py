# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""NumPy array file metadata extractor.

References:
    - https://numpy.org/neps/nep-0001-npy-format.html
    - https://numpy.org/doc/stable/reference/generated/numpy.lib.format.html
"""

from __future__ import annotations

import io
import logging
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import IO, Any, cast

from pitloom.core.ai_metadata import (
    MAX_MODEL_ENTRIES,
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    source_metadata,
)
from pitloom.core.claim import TECHNIQUE_CODE_LOOKUP, TECHNIQUE_ELEMENT_COUNT
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import LegacyForm, record_legacy_claim
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.core.quote_source import quote_source
from pitloom.extract.ai_model._content_claims import (
    content_source,
    measured_claim,
    record_model_claim,
)
from pitloom.extract.ai_model.archive_member import open_model_binary
from pitloom.extract.ai_model.limits import ModelLimitExceeded, ModelOverCap
from pitloom.extract.ai_model.reader_requirements import (
    REQUIREMENTS,
    missing_library,
)
from pitloom.logging_config import loggable
from pitloom.messages.files import Cap

log = logging.getLogger(__name__)

#: What numpy's header readers return: shape, Fortran order, dtype.
_ArrayHeader = tuple[tuple[int, ...], bool, Any]

# Maps NPY format major version -> header encoding.
#   Version 1.x: 2-byte LE uint16 header-length field, latin1 encoding.
#   Version 2.x: 4-byte LE uint32 header-length field, latin1 encoding.
#   Version 3.x: 4-byte LE uint32 header-length field, UTF-8 encoding.
# Unknown future versions default to utf-8 (the newer, stricter encoding).
_NPY_HEADER_ENCODING: dict[int, str] = {1: "latin1", 2: "latin1", 3: "utf-8"}
#: Property -> the key of the header dictionary it is read from, as a
#: claim's location names it.
_NPY_HEADER_KEYS = {"array_shape": "header/shape", "array_dtype": "header/descr"}

# Largest header numpy itself accepts (its ``max_header_size`` default).
# numpy reads the declared number of header bytes before it checks that, so
# a 4 GiB declaration in a few compressed bytes is checked here first.
_MAX_NPY_HEADER_BYTES = 10000


def _bounded_header(fp: IO[bytes], major: int) -> IO[bytes]:
    """The header-length field and header of the array at *fp* (just past
    the magic and version), as a stream numpy can parse.

    Raises:
        ModelLimitExceeded: The declared header is over
            :data:`_MAX_NPY_HEADER_BYTES`; nothing of it was read.
        ValueError: The length field is cut short.
    """
    width = 2 if major == 1 else 4
    prefix = fp.read(width)
    if len(prefix) < width:
        raise ValueError("truncated .npy header")
    length = int.from_bytes(prefix, "little")
    if length > _MAX_NPY_HEADER_BYTES:
        raise ModelOverCap(Cap(_MAX_NPY_HEADER_BYTES, "byte", ".npy-header"))
    return io.BytesIO(prefix + fp.read(length))


def _read_npy_version(model_path: Path) -> tuple[int, int]:
    """Read the NPY format version from bytes 6-7 of a ``.npy`` file.

    The ``.npy`` binary layout always starts with the 6-byte magic prefix
    ``b'\\x93NUMPY'`` followed immediately by one unsigned byte for the major
    version and one for the minor version.

    Args:
        model_path: Path to a ``.npy`` file.

    Returns:
        Tuple of ``(major, minor)`` version numbers (e.g. ``(1, 0)``).

    Raises:
        ValueError: If the file is shorter than 8 bytes or the magic prefix
            is absent.
    """
    with model_path.open("rb") as fh:
        header = fh.read(8)
    if len(header) < 8 or header[:6] != b"\x93NUMPY":
        raise ValueError(f"Not a valid .npy file: {quote_source(model_path)}")
    return header[6], header[7]


def _read_npy_metadata(
    model_path: Path,
) -> tuple[str, dict[str, str], dict[str, str]]:
    """Helper to read .npy format metadata. The ``format_version`` entry
    stays a string with no claim: the SBOM holds no format version, and the
    entry goes with the output change of wiring step 3."""
    # pylint: disable-next=import-outside-toplevel
    import numpy as np

    major, minor = _read_npy_version(model_path)
    with model_path.open("rb") as fh:
        fh.seek(8)
        _bounded_header(fh, major)
    format_version = f"{major}.{minor}"
    encoding = _NPY_HEADER_ENCODING.get(major, "utf-8")
    properties = {"header_encoding": encoding}
    label = model_path.name
    provenance = {
        "format_version": provenance_segment(
            provenance_source(label),
            "Field",
            ".npy format header version (bytes 6-7)",
        )
    }
    # The encoding is not stored: the format version's major number implies it.
    record_legacy_claim(
        provenance,
        measured_claim(
            "properties.header_encoding",
            content_source(label, "header/version[bytes 6-7]"),
            TECHNIQUE_CODE_LOOKUP,
        ),
        LegacyForm(field=".npy header encoding (from format version)"),
    )
    # mmap_mode='r' reads shape/dtype from header without loading full tensor
    arr = np.load(str(model_path), mmap_mode="r", allow_pickle=False)
    # The array's shape and dtype are file properties, not model inputs.
    properties["array_shape"] = "x".join(map(str, arr.shape)) or "scalar"
    properties["array_dtype"] = str(arr.dtype)
    for key, location in _NPY_HEADER_KEYS.items():
        record_model_claim(
            provenance, f"properties.{key}", label, location, ".npy header"
        )
    # np.memmap has no close() of its own -- drop the only reference now
    # that shape/dtype are copied out, so the mapped file handle is
    # released deterministically here rather than implicitly whenever the
    # interpreter next collects this function's frame.
    del arr

    return format_version, properties, provenance


def _shim_read_array_header(fp: Any, version: tuple[int, int]) -> _ArrayHeader:
    """Shim for reading numpy array headers across numpy 1.x and 2.x."""
    # pylint: disable-next=import-outside-toplevel
    import numpy.lib.format as numpy_format

    # Untyped before numpy 2.5 and typed after: an ``Any`` view needs no
    # ``type: ignore`` that one of the two would call unused.
    fmt: Any = numpy_format
    if hasattr(fmt, "_read_array_header"):
        # pylint: disable-next=protected-access
        return cast(_ArrayHeader, fmt._read_array_header(fp, version))
    if version == (1, 0):
        return cast(_ArrayHeader, fmt.read_array_header_1_0(fp))
    if version == (2, 0):
        return cast(_ArrayHeader, fmt.read_array_header_2_0(fp))

    # Fallback for version (3, 0) on numpy >= 2.0 where _read_array_header is removed
    # and read_array_header_3_0 is not exposed.
    # (3, 0) uses 4-byte uint for length and utf-8.
    # Format specification:
    # https://numpy.org/doc/stable/reference/generated/numpy.lib.format.html
    # pylint: disable-next=import-outside-toplevel
    import ast

    # pylint: disable-next=import-outside-toplevel
    import struct

    hlength_str = fp.read(4)
    header_length = struct.unpack("<I", hlength_str)[0]
    text = fp.read(header_length).decode("utf-8")
    d = ast.literal_eval(text)
    return (d["shape"], d["fortran_order"], fmt.descr_to_dtype(d["descr"]))


def _read_npz_metadata(
    model_path: Path,
) -> tuple[dict[str, str], dict[str, str]]:
    """Helper to read .npz format metadata."""
    # pylint: disable-next=import-outside-toplevel
    import numpy as np

    # pylint: disable-next=import-outside-toplevel
    from numpy.lib.format import read_magic as numpy_read_magic

    read_magic: Callable[..., Any] = numpy_read_magic  # untyped before numpy 2.5

    # np.load reads the handle that was checked and leaves it open.
    with (
        open_model_binary(model_path) as fh,
        np.load(fh, allow_pickle=False) as npzfile,
    ):
        members = [n for n in npzfile.zip.namelist() if n.endswith(".npy")]
        # Headers are checked for the first members only, as the entry cap
        # bounded the work before.
        for archive_name in members[: MAX_MODEL_ENTRIES + 1]:
            with npzfile.zip.open(archive_name) as f:
                version = read_magic(f)
                header = _bounded_header(f, version[0])
                _shim_read_array_header(header, version)  # a bad header raises
    # The arrays are not model inputs: only their number is recorded.
    properties = {"array_count": str(len(members))}
    provenance: dict[str, str] = {}
    # Counted by Pitloom; no location: what is counted is told by the field.
    record_legacy_claim(
        provenance,
        measured_claim(
            "properties.array_count",
            content_source(model_path.name),
            TECHNIQUE_ELEMENT_COUNT,
        ),
        LegacyForm(field=".npz archive members"),
    )

    return properties, provenance


def _detect_numpy_kind(model_path: Path) -> str | None:
    """Detect whether file is a .npy file, .npz archive, or unrecognised."""
    try:
        with model_path.open("rb") as fh:
            magic = fh.read(8)
            if len(magic) >= 6 and magic[:6] == b"\x93NUMPY":
                return "npy"
    except OSError:
        pass

    try:
        if zipfile.is_zipfile(model_path):
            return "npz"
    except (OSError, zipfile.BadZipFile):
        pass

    suffix = model_path.suffix.lower()
    if suffix == ".npz":
        return "npz"
    if suffix == ".npy":
        return "npy"
    return None


def read_numpy(model_path: Path) -> AiModelMetadata:
    """Extract metadata from a NumPy array file (``.npy`` or ``.npz``).

    Requires the ``numpy`` package (``pip install numpy``).

    For ``.npy`` files the format version is read directly from the file
    header bytes 6-7 and stored in ``properties``:

    - **Version 1.x** -- 2-byte header-length field, latin1-encoded header.
    - **Version 2.x** -- 4-byte header-length field, latin1-encoded header.
    - **Version 3.x** -- 4-byte header-length field, UTF-8-encoded header.

    Shape and dtype are extracted via memory-mapping so the full tensor data
    is never loaded.  An ``.npy`` file's shape and dtype are file
    ``properties`` (``array_shape``, ``array_dtype``); an ``.npz`` archive's
    array count is ``array_count``.  Arrays are weights or data, not model
    inputs, so :attr:`~AiModelMetadata.inputs` stays empty.  Per-array NPY
    version is not surfaced for ``.npz`` files.

    Neither format embeds a model name, description, or training
    configuration, so :attr:`~AiModelMetadata.name`,
    :attr:`~AiModelMetadata.description`, and
    :attr:`~AiModelMetadata.version` are always ``None``.

    Args:
        model_path: Path to a ``.npy`` or ``.npz`` file.

    Returns:
        AiModelMetadata with the array information in ``properties``.

    Raises:
        ImportError: If ``numpy`` is not installed, or fails to import.
        ValueError: If the file cannot be read as a valid NumPy file.
        pitloom.extract.ai_model.limits.ModelLimitExceeded: A header is over
            its bound.
    """
    try:  # once, before any read: the helpers' own imports then cannot fail
        __import__(REQUIREMENTS[AiModelFormat.NUMPY].module)
    except Exception as exc:  # a broken install raises more than ImportError
        reraise_internal(exc)
        raise missing_library(AiModelFormat.NUMPY, exc) from exc

    format_version: str | None = None
    properties: dict[str, str] = {}
    provenance: dict[str, str] = {}

    kind = _detect_numpy_kind(model_path)
    try:
        if kind == "npy":
            format_version, properties, provenance = _read_npy_metadata(model_path)
        elif kind == "npz":
            properties, provenance = _read_npz_metadata(model_path)
    except ModelLimitExceeded:
        raise
    except Exception as exc:
        reraise_internal(exc)
        log.debug(
            "Failed to read NumPy file %s: %s",
            loggable(str(model_path)),
            loggable(str(exc)),
        )
        raise ValueError(
            f"Failed to read NumPy file {quote_source(model_path)}: {exc}"
        ) from exc

    # No claim: the constant type goes with the output change of wiring
    # step 3 (a type of model is written only when observed).
    provenance["type_of_model"] = provenance_segment(
        provenance_source(model_path.name), "Field", "format type"
    )
    return AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name=model_path.name,
            model_format=AiModelFormat.NUMPY,
            format_version=format_version,
            framework="numpy",
        ),
        type_of_model="numpy array",
        properties=properties,
        **source_metadata(properties),
        provenance=provenance,
    )
