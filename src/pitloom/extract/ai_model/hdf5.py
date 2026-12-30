# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Generic HDF5 model metadata extractor with Keras v1/v2 legacy support.

HDF5 is a general-purpose hierarchical data format used by many frameworks.
Keras v1 and v2 stored models in HDF5 (``.h5`` / ``.hdf5``) with a set of
JSON-encoded root attributes.  This extractor reads the following root
attributes opportunistically -- any HDF5 model that happens to carry them
will have the corresponding metadata extracted and recorded:

- ``keras_version``
  -> ``format_info.framework_version`` (and ``format_info.format_version``,
  ``v1`` or ``v2``, from its major number)
- ``backend``
  -> ``properties["backend"]``
- ``model_config.class_name``
  -> :attr:`~AiModelMetadata.type_of_model`
- ``model_config.config.name``
  -> :attr:`~AiModelMetadata.name`
- Scalar entries of ``model_config.config``
  -> :attr:`~AiModelMetadata.hyperparameters`
- ``model_config.config.layers`` count (of ``model_config.config``, when it
  is the list of layers Keras 1 writes)
  -> ``properties["layer_count"]``
- A layer's ``batch_input_shape``, ``batch_shape`` or
  ``build_config.input_shape``, else the model's
  ``build_config.input_shape`` or ``config.build_input_shape``
  -> :attr:`~AiModelMetadata.inputs`
- ``training_config.optimizer_config.class_name``
  -> ``properties["optimizer"]``
- ``training_config.loss``
  -> ``properties["loss"]``
- ``training_config.metrics``
  -> ``properties["metrics"]``

A **per-field provenance entry** is recorded for every populated field so
that downstream consumers can trace each value back to its exact HDF5
attribute and JSON path.

For plain HDF5 files without any of these attributes the extractor returns a
minimal :class:`~pitloom.core.ai_metadata.AiModelMetadata` with only
``format_info`` set.

The JSON attributes are parsed by :mod:`pitloom.extract.ai_model.hdf5_config`
and :mod:`pitloom.extract.ai_model.keras_training_config`.

Native Keras v3 models use the ``.keras`` format (ZIP archive) and are
handled by the separate :mod:`pitloom.extract.ai_model.keras` extractor.

References:
    - https://docs.hdfgroup.org/hdf5/
    - https://keras.io/api/saving/model_saving_and_loading/
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, NamedTuple

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.canonical_json import canonical_json
from pitloom.core.claim import TECHNIQUE_FORMAT_SIGNATURE
from pitloom.core.claim_entry import record_claim
from pitloom.core.internal_error import reraise_internal
from pitloom.core.masked_cut import masked_start
from pitloom.core.model_keys import (
    MODEL_FORMAT_KEY,
    MODEL_FORMAT_VERSION_KEY,
    property_key,
)
from pitloom.core.quote_source import quote_source
from pitloom.core.scalar_text import scalar_type
from pitloom.core.source_metadata import source_metadata, value_text
from pitloom.extract.ai_model._content_claims import (
    content_source,
    cut_claim,
    model_claim,
    record_looked_up,
    record_measured_claim,
    record_model_claim,
)
from pitloom.extract.ai_model._hdf5_warnings import (
    log_attribute_problem,
    log_model_config_problem,
    log_training_config_problem,
)
from pitloom.extract.ai_model.hdf5_config import (
    RAW_CONFIG_CHARS,
    RAW_CONFIG_KEY,
    parse_model_config,
)
from pitloom.extract.ai_model.keras_training_config import parse_training_config
from pitloom.extract.ai_model.limits import field_cap
from pitloom.extract.ai_model.reader_requirements import missing_library
from pitloom.logging_config import loggable
from pitloom.messages.files import Cap, warn_over_cap

log = logging.getLogger(__name__)

# Elements of a string array decoded at a time.
_DECODE_BLOCK = 1 << 16
# Most numbers of a float or complex array attribute written as JSON text:
# each costs a Python object and its text, and variable-length entries may
# all point at one stored block, so a small file can hold any number of them.
_MAX_ARRAY_NUMBERS = 1 << 16
_ARRAY_CAP = Cap(_MAX_ARRAY_NUMBERS, "element", "HDF5-array")

# What reading one attribute raises: h5py's TypeError for a type with no NumPy
# equivalent, OSError for a damaged one, or _UnsupportedAttribute.
_READ_ERRORS = (TypeError, ValueError, OSError)
#: The root attributes read, in the order their warnings come.
_ROOT_ATTRIBUTES = ("keras_version", "model_config", "training_config", "backend")
#: The root attribute Keras writes on an HDF5 model, read as a location.
_KERAS_VERSION_AT = "/@keras_version"


class _UnsupportedAttribute(ValueError):
    """An attribute value that is not written as text: its bytes are not stable
    text."""


class _ArrayOverCap(_UnsupportedAttribute):
    """A float or complex array over :data:`_ARRAY_CAP`: left out, and said
    by :func:`~pitloom.messages.files.warn_over_cap` once the model's format
    is known."""


def _decode_text_array(value: Any) -> str:
    """The elements of a fixed-length ``S``/``U`` array, one per line, in
    blocks: a Python object per element costs ~160 bytes, so decoding them all
    at once multiplies the array's size."""
    flat = value.reshape(-1)
    is_bytes = value.dtype.kind == "S"
    parts: list[str] = []
    for start in range(0, flat.size, _DECODE_BLOCK):
        block = flat[start : start + _DECODE_BLOCK].tolist()
        parts.append(
            b"\n".join(block).decode("utf-8", errors="replace")
            if is_bytes
            else "\n".join(block)
        )
    return "\n".join(parts)


def _is_float_array(value: Any) -> bool:
    """Whether *value* is an array of floating-point or complex numbers, or a
    variable-length one: an object array of such arrays. Integers and
    booleans are not: a string may be stored as a byte array."""
    dtype = getattr(value, "dtype", None)
    if dtype is None or not getattr(value, "ndim", 0):
        return False
    if dtype.kind in "fc":
        return True
    if dtype.kind != "O" or not value.size:
        return False
    return _is_float_array(value.reshape(-1)[0])


def _count_numbers(value: Any, left: int) -> int:
    """*left* less the numbers of the array *value*, an empty row of a
    variable-length one counting as one; stops once below zero."""
    if value.dtype.kind != "O":
        return left - max(value.size, 1)
    if value.size > left:
        return -1
    for row in value.reshape(-1):
        left = _count_numbers(row, left)
        if left < 0:
            break
    return left


def _rows(value: Any) -> Any:
    """The array *value* as nested lists, variable-length rows too."""
    if value.dtype.kind == "O":
        return [_rows(row) for row in value]
    return value.tolist()


def _array_json(value: Any) -> str:
    """The canonical JSON text of a float or complex array (a complex number
    as its ``str()``). An array of no elements is ``[]``: a shape such as
    ``(10**9, 0)`` stores nothing, yet would list as that many empty lists.

    Raises:
        _ArrayOverCap: Over :data:`_MAX_ARRAY_NUMBERS` numbers.
    """
    if not value.size:
        return "[]"
    if _count_numbers(value, _MAX_ARRAY_NUMBERS) < 0:
        raise _ArrayOverCap(f"an array of over {_MAX_ARRAY_NUMBERS} numbers")
    return canonical_json(_rows(value))


def _decode_h5_value(value: Any) -> str:
    """A value that is no string and no array of a dtype read above: its
    bytes as text, else (a number, a complex one too) its
    :func:`~pitloom.core.source_metadata.value_text`."""
    is_complex = getattr(getattr(value, "dtype", None), "kind", None) == "c"
    if hasattr(value, "tobytes") and scalar_type(value) is None and not is_complex:
        return str(value.tobytes().decode("utf-8", errors="replace"))
    return value_text(value)


def _decode_h5_attr(value: Any) -> str | None:
    """Decode an h5py attribute value to a Python string.

    h5py may return string attributes as ``str``, ``bytes``, or
    ``numpy.bytes_`` depending on version and how the file was written. An
    array of strings is one element per line: a fixed-length one (``bytes_``
    or ``str_`` dtype) in bulk, one holding Python objects (``object`` dtype,
    what ``h5py.string_dtype()`` arrays read as) element by element. The raw
    buffer of an array holding objects is never used: it is pointers, which
    differ per run.

    A numeric or boolean attribute is its
    :func:`~pitloom.core.source_metadata.value_text` (a complex number its
    ``str()``); an array of floating-point or complex numbers (a
    variable-length one too) its canonical JSON text; an array of integers
    or booleans its bytes as text. An attribute with an
    empty dataspace (``h5py.Empty``) has a dtype but no data, and decodes to
    ``None``.

    Raises:
        _UnsupportedAttribute: A compound dtype with an object field.
        _ArrayOverCap: A float or complex array over
            :data:`_MAX_ARRAY_NUMBERS`.
    """
    if value is None or getattr(value, "shape", ()) is None:
        return None  # absent, or an empty dataspace (h5py.Empty): no data
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    dtype = getattr(value, "dtype", None)
    if _is_float_array(value):
        return _array_json(value)
    if dtype is not None and dtype.hasobject:
        if dtype.kind != "O":
            raise _UnsupportedAttribute(
                f"a compound type with a string field ({dtype})"
            )
        leaves = value.reshape(-1).tolist()
        return "\n".join(str(_decode_h5_attr(leaf)) for leaf in leaves)
    if getattr(dtype, "kind", None) in ("S", "U"):
        return _decode_text_array(value)
    return _decode_h5_value(value)


class _Attribute(NamedTuple):
    """A root attribute as read: its text, and its value when that is a
    number or a boolean (else ``None``), for ``value_type``."""

    text: str | None
    scalar: Any = None
    #: The name of an attribute left out as an array over :data:`_ARRAY_CAP`.
    over_cap: str | None = None


def _read_attr(attrs: Any, name: str) -> _Attribute:
    """Root attribute *name*; no text when it is absent. One that cannot be
    read (a type h5py has no NumPy equivalent for, a compound with a string
    field) is one ``WARNING:`` naming the fields it would set; an array over
    :data:`_ARRAY_CAP` is named in ``over_cap`` for the caller to say."""
    try:
        value = attrs.get(name)
        text = _decode_h5_attr(value)
    except _ArrayOverCap:
        return _Attribute(None, over_cap=name)
    except _READ_ERRORS as exc:
        reraise_internal(exc)
        log_attribute_problem(name, exc)
        return _Attribute(None)
    return _Attribute(text, value if scalar_type(value) is not None else None)


def _warn_attributes_over_cap(
    attributes: tuple[_Attribute, ...], fmt: AiModelFormat, where: str
) -> None:
    """Say each of *attributes* left out over :data:`_ARRAY_CAP`, naming the
    model, *fmt* file *where*."""
    for attr in attributes:
        if attr.over_cap:
            cap = field_cap(_ARRAY_CAP, fmt)
            warn_over_cap(log, cap, where, f"{attr.over_cap} attribute not read")


def _keras_format_version(keras_version: str) -> str | None:
    """The Keras HDF5 format generation, ``v1`` for Keras 1.x and ``v2``
    for any later version of ``keras_version`` (the Keras library version,
    e.g. ``2.15.0``, not the model's); ``None`` when its major part is not
    ASCII digits alone (``dev``, ``+1``, `` 1``, ``-3``), which tells no
    generation. Its claim: :func:`_record_keras_format`; the framework's
    version has none (the SBOM holds none)."""
    major = keras_version.split(".", 1)[0]
    # ``int()`` would take a sign, spaces, underscores and non-ASCII digits.
    if not (major.isascii() and major.isdigit()):
        return None
    return "v1" if int(major) == 1 else "v2"


def _record_keras_format(
    provenance: dict[str, str], label: str, format_version: str | None
) -> None:
    """Record how the HDF5 file *label* is told a Keras model: by the
    ``keras_version`` attribute Keras writes on its root (``Keras``, the
    format; ``measured``), and its format generation looked up from that
    version (``declared``, resting on the version stated) when one was."""
    source = content_source(label, _KERAS_VERSION_AT)
    record_measured_claim(
        provenance, MODEL_FORMAT_KEY, source, TECHNIQUE_FORMAT_SIGNATURE
    )
    if format_version is not None:
        record_looked_up(provenance, MODEL_FORMAT_VERSION_KEY, label, _KERAS_VERSION_AT)


def _record_raw_config(raw: str, label: str, provenance: dict[str, str]) -> str:
    """The start of *raw*, a ``model_config`` no class or name was read
    from, kept as it is, but not cut inside a credential
    (:func:`~pitloom.core.masked_cut.masked_start`); its claim, read at the
    attribute, says ``Change: cut`` when *raw* is longer than
    what is kept."""
    claim = model_claim(property_key(RAW_CONFIG_KEY), label, "/@model_config")
    if len(raw) > RAW_CONFIG_CHARS:
        claim = cut_claim(claim)
    record_claim(provenance, claim)
    return masked_start(raw, RAW_CONFIG_CHARS)


# pylint: disable-next=too-many-locals
def read_hdf5(model_path: Path) -> AiModelMetadata:
    """Extract metadata from a generic HDF5 file (``.h5`` or ``.hdf5``).

    Requires the ``h5py`` package (``pip install h5py``).

    Reads ``keras_version``, ``backend``, ``model_config``, and
    ``training_config`` root attributes opportunistically -- any HDF5 model
    that carries those attributes will have its metadata extracted.
    See the module docstring for the full list of extracted fields and their
    HDF5/JSON source paths.

    For native Keras v3 (``.keras``) files use
    :func:`pitloom.extract.ai_model.keras.read_keras` instead.

    Args:
        model_path: Path to a ``.h5`` or ``.hdf5`` file.

    Returns:
        :class:`~pitloom.core.ai_metadata.AiModelMetadata` with all
        available fields populated.  Plain HDF5 files without recognised
        root attributes return a minimal object with only ``format_info``
        set.

    Raises:
        ImportError: If ``h5py`` is not installed.
        ValueError: If the file cannot be read as a valid HDF5 file.
    """
    try:
        # pylint: disable-next=import-outside-toplevel
        import h5py
    except Exception as exc:  # a broken install raises more than ImportError
        reraise_internal(exc)
        raise missing_library(AiModelFormat.HDF5, exc) from exc

    try:
        hf = h5py.File(str(model_path), "r")
    except Exception as exc:
        reraise_internal(exc)
        log.debug(
            "Failed to open HDF5 file %s: %s",
            loggable(str(model_path)),
            loggable(str(exc)),
        )
        raise ValueError(
            f"Failed to read HDF5 file {quote_source(model_path)}: {exc}"
        ) from exc

    with hf:
        label = model_path.name
        format_version: str | None = None
        framework: str | None = None
        framework_version: str | None = None
        name: str | None = None
        type_of_model: str | None = None
        hyperparameters: dict[str, Any] = {}
        properties: dict[str, str] = {}
        natives: dict[str, Any] = {}
        inputs: list[dict[str, Any]] = []
        provenance: dict[str, str] = {}

        attributes = tuple(_read_attr(hf.attrs, name) for name in _ROOT_ATTRIBUTES)
        keras_version, model_config, training_config, backend = attributes
        keras_version_raw = keras_version.text
        model_config_raw = model_config.text
        training_config_raw = training_config.text

        fmt = AiModelFormat.KERAS if keras_version_raw else AiModelFormat.HDF5
        _warn_attributes_over_cap(attributes, fmt, str(model_path))
        if keras_version_raw:
            framework = "keras"
            framework_version = keras_version_raw
            format_version = _keras_format_version(keras_version_raw)
            _record_keras_format(provenance, label, format_version)

        if backend.text:
            properties["backend"] = backend.text
            record_model_claim(provenance, property_key("backend"), label, "/@backend")

        if model_config_raw:
            type_of_model, name, problem = parse_model_config(
                model_config_raw,
                label,
                hyperparameters,
                inputs,
                properties,
                provenance,
                natives,
            )
            kept_raw = not type_of_model and not name
            if kept_raw:
                properties[RAW_CONFIG_KEY] = _record_raw_config(
                    model_config_raw, label, provenance
                )
            log_model_config_problem(
                problem, model_config_raw, kept_raw, fmt, str(model_path)
            )

        if training_config_raw:
            log_training_config_problem(
                parse_training_config(
                    training_config_raw, label, properties, provenance, natives
                )
            )

    # A number or boolean attribute is typed; its text is never cut (64 bits).
    for key, attr in (("backend", backend), (RAW_CONFIG_KEY, model_config)):
        if key in properties and attr.scalar is not None:
            natives[key] = attr.scalar
    return AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name=model_path.name,
            model_format=fmt,
            opened_as=AiModelFormat.HDF5,
            format_version=format_version,
            framework=framework,
            framework_version=framework_version,
        ),
        name=name,
        type_of_model=type_of_model,
        hyperparameters=hyperparameters,
        properties=properties,
        **source_metadata(properties, natives),
        inputs=inputs,
        provenance=provenance,
    )
