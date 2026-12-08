# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Safetensors model metadata extractor."""

from __future__ import annotations

import heapq
import logging
import struct
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

from pitloom.core.ai_metadata import (
    MAX_MODEL_ENTRIES,
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
    source_metadata,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import record_legacy_claim
from pitloom.core.model_originators import ORIGINATORS_PROVENANCE_KEY, originator_names
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.core.quote_source import quote_source
from pitloom.extract.ai_model._content_claims import (
    content_source,
    json_pointer,
    model_claim,
    record_key_claims,
)
from pitloom.extract.ai_model._stated_text import first_stated_text
from pitloom.extract.ai_model.limits import ModelLimitExceeded, ModelOverCap
from pitloom.extract.ai_model.parameter_count import derived_parameter_count
from pitloom.extract.ai_model.reader_requirements import missing_library
from pitloom.logging_config import loggable
from pitloom.messages.files import Cap

log = logging.getLogger(__name__)

#: The ``__metadata__`` keys stating the licence, in the order tried: the
#: ModelSpec key (stable-diffusion-xl-base-1.0, stable-cascade), then the
#: plain ``license`` key Lightricks LTX-Video and LTX-2 write (a name, or
#: the whole licence text). The format defines neither.
_LICENSE_KEYS = ("modelspec.license", "license")
#: The ModelSpec key of the one author.
_AUTHOR_KEY = "modelspec.author"
#: The JSON header's key of the free-form string map.
_METADATA = "__metadata__"

#: Longest JSON header the format allows: ``safetensors``' own
#: ``MAX_HEADER_SIZE``, inclusive. It decides whether a file is Safetensors
#: at all (``reader.detect_ai_model_format_from_header``).
SAFETENSORS_FORMAT_MAX_HEADER_BYTES = 100_000_000

#: Longest JSON header read. ``safetensors`` builds every entry in Python and
#: again in a dict, at tens of times the header's size; a real model's is
#: well under a MiB. Kept below the format's limit, so a header between the
#: two is detected and refused with its size, not called an unsupported
#: format.
MAX_SAFETENSORS_HEADER_BYTES = 16 * 1024 * 1024


#: The ``__metadata__`` keys of the framework (``pt`` for PyTorch), in the
#: order tried.
_FRAMEWORK_KEYS = ("format", "modelspec.implementation")
#: The framework each ``format`` token names, as sibling readers spell it; an
#: unknown token stays as written, and ``properties`` keeps the raw one.
_FORMAT_FRAMEWORKS: Final = MappingProxyType(
    {"pt": "pytorch", "tf": "tensorflow", "flax": "flax", "np": "numpy", "mlx": "mlx"}
)

#: The ``__metadata__`` keys of each field, in the order tried:
#: name, description, version, architecture, quantization. kohya-ss
#: ``ss_base_model_version`` names the base model, not this one: it stays in
#: ``properties`` only. ``model_version`` is LTX-2's.
_STATED_KEYS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("name", ("modelspec.title", "name")),
    ("description", ("modelspec.description", "description")),
    ("version", ("modelspec.version", "version", "model_version")),
    ("architecture", ("modelspec.architecture", "architecture")),
    ("quantization", ("modelspec.precision", "precision")),
)


def _check_header_length(model_path: Path) -> None:
    """Refuse a file whose 8-byte little-endian header length is over
    :data:`MAX_SAFETENSORS_HEADER_BYTES`, before ``safetensors`` reads it.

    Raises:
        ModelLimitExceeded: The declared header is over the cap.
        OSError: The file cannot be read.
    """
    with model_path.open("rb") as fh:
        prefix = fh.read(8)
    if len(prefix) == 8:
        (length,) = struct.unpack("<Q", prefix)
        if length > MAX_SAFETENSORS_HEADER_BYTES:
            cap = Cap(MAX_SAFETENSORS_HEADER_BYTES, "byte", "Safetensors-header")
            raise ModelOverCap(cap)


def _stable_metadata(raw: dict[str, str]) -> dict[str, str]:
    """*raw* with a stable order where the entry cap can cut it.

    ``safetensors`` returns ``__metadata__`` in an order that differs from one
    process to the next, and the cap keeps the first entries: over the cap, the
    smallest keys stay, in key order, one past the cap so that the scanner
    still sees the map is too long. Under it, every entry stays and the
    output is sorted downstream.
    """
    if len(raw) <= MAX_MODEL_ENTRIES:
        return raw
    return dict(heapq.nsmallest(MAX_MODEL_ENTRIES + 1, raw.items()))


def _read_header(
    model_path: Path, safe_open: Any, provenance: dict[str, str]
) -> tuple[dict[str, str], int | None]:
    """The ``__metadata__`` map and the parameter count (its provenance set in
    *provenance*) of *model_path*, read with *safe_open*.

    Raises:
        ModelLimitExceeded: The declared header is over the cap.
        ValueError: The file cannot be read as a Safetensors file.
    """
    try:
        _check_header_length(model_path)
        # Use numpy framework to avoid requiring torch/tf; metadata-only read
        with safe_open(
            str(model_path),
            framework="numpy",
        ) as f:
            metadata: dict[str, str] = f.metadata() or {}
            # Every tensor; the header alone gives each shape, no tensor data
            # is read.
            parameter_count = derived_parameter_count(
                (f.get_slice(k).get_shape() for k in f.keys()),
                content_source(model_path.name, "tensor shapes"),
                provenance,
                str(model_path),
            )
    except ModelLimitExceeded:
        raise
    except Exception as exc:
        reraise_internal(exc)
        log.debug(
            "Failed to read Safetensors file %s: %s",
            loggable(str(model_path)),
            loggable(str(exc)),
        )
        raise ValueError(
            f"Failed to read Safetensors file {quote_source(model_path)}: {exc}"
        ) from exc
    return metadata, parameter_count


def _location(key: str) -> str:
    """Where the ``__metadata__`` key *key* is: ``#`` and a JSON Pointer into
    the JSON header (ruled), ``#/__metadata__/modelspec.author``."""
    return "#" + json_pointer(_METADATA, key)


def _text(key: str) -> str:
    """The ``Field`` text of today's entry for *key*."""
    return f"{_METADATA}.{key}"


def _record_key(provenance: dict[str, str], field: str, label: str, key: str) -> None:
    """Record that *field* is read at the ``__metadata__`` key *key* of the
    file *label*."""
    claim, form = model_claim(field, label, _location(key), _text(key))
    record_legacy_claim(provenance, claim, form)


def _originators(
    metadata: dict[str, str], label: str, provenance: dict[str, str]
) -> list[str]:
    """The one originator of ``modelspec.author``: a name may hold a comma,
    so it is not split."""
    names = originator_names(metadata.get(_AUTHOR_KEY))
    if names:
        _record_key(provenance, ORIGINATORS_PROVENANCE_KEY, label, _AUTHOR_KEY)
    return names


def _license(
    metadata: dict[str, str], label: str, provenance: dict[str, str]
) -> str | None:
    """The model licence of the first of :data:`_LICENSE_KEYS` that is not
    blank (a licence name, an SPDX expression or a licence text, as
    written). Free text, so this reader calls no SPDX-only warning; the
    assembler's own classification still reports a value that looks like a
    broken expression. The format has no licence key of its own."""
    found = first_stated_text(metadata, _LICENSE_KEYS)
    if found is None:
        return None
    _record_key(provenance, "license", label, found[0])
    return found[1]


def _stated_field(
    metadata: dict[str, str],
    field: str,
    keys: tuple[str, ...],
    label: str,
    provenance: dict[str, str],
) -> str | None:
    """The text of the first of *keys* in *metadata* that is not blank, with
    *field*'s claim read at that key."""
    found = first_stated_text(metadata, keys)
    if found is None:
        return None
    _record_key(provenance, field, label, found[0])
    return found[1]


def _framework(
    metadata: dict[str, str], label: str, provenance: dict[str, str]
) -> str | None:
    """The framework of the first of :data:`_FRAMEWORK_KEYS` that is not
    blank, a ``format`` token as sibling readers spell it. Its entry stays
    a string with no claim: the SBOM holds no framework, and the entry goes
    with the output change of wiring step 3."""
    found = first_stated_text(metadata, _FRAMEWORK_KEYS)
    if found is None:
        return None
    provenance["framework"] = provenance_segment(
        provenance_source(label), "Field", _text(found[0])
    )
    if found[0] == "format":
        return _FORMAT_FRAMEWORKS.get(found[1], found[1])
    return found[1]


def read_safetensors(model_path: Path) -> AiModelMetadata:
    """Extract metadata from a Safetensors model file.

    Requires the ``safetensors`` package (``pip install safetensors``).

    The Safetensors format stores an optional ``__metadata__`` dict in its
    header alongside tensor descriptors (name, dtype, shape). This extractor
    reads only the header -- it does not load tensor data into memory.

    The well-known keys are looked up in the whole ``__metadata__``. Over
    :data:`~pitloom.extract.ai_model.limits.MAX_MODEL_ENTRIES` entries, only
    what is kept as ``properties`` and ``raw_metadata`` is cut to its
    smallest keys (see :func:`_stable_metadata`).

    Commonly stored ``__metadata__`` keys (by convention):
    - ``modelspec.architecture`` -> architecture
    - ``modelspec.title`` or ``name`` -> name
    - ``modelspec.description`` or ``description`` -> description
    - ``modelspec.version``, ``version`` or ``model_version`` -> version
    - ``modelspec.precision`` -> quantization (e.g. "fp16", "bf16")
    - ``modelspec.author`` -> one originator (not split on commas)
    - ``modelspec.license`` or ``license`` -> the licence, as written

    ``parameter_count`` is the sum of the elements of every tensor, from the
    header's shapes. A model sharded over several files gets each file's own
    count. The format itself has no author key; only ModelSpec's is read.

    Args:
        model_path: Path to a ``.safetensors`` file.

    Returns:
        AiModelMetadata with available fields populated.

    Raises:
        ImportError: If ``safetensors`` is not installed.
        ModelLimitExceeded: If the declared header is over
            :data:`MAX_SAFETENSORS_HEADER_BYTES`.
        ValueError: If the file cannot be read as a valid Safetensors file.
    """
    try:
        # pylint: disable-next=import-outside-toplevel
        from safetensors import safe_open
    except Exception as exc:  # a broken install raises more than ImportError
        reraise_internal(exc)
        raise missing_library(AiModelFormat.SAFETENSORS, exc) from exc

    label = model_path.name
    provenance: dict[str, str] = {}
    metadata, parameter_count = _read_header(model_path, safe_open, provenance)

    # Some Safetensors files record the originating framework under "format"
    # (e.g. "pt" for PyTorch) or "modelspec.implementation".
    framework = _framework(metadata, label, provenance)

    # Well-known keys of __metadata__; a blank value reads as absent and
    # gives way to the next key.
    name, description, version, architecture, quantization = (
        _stated_field(metadata, field, keys, label, provenance)
        for field, keys in _STATED_KEYS
    )

    # The well-known keys above came from the whole map; only what is kept
    # below is cut. Exact per-key provenance: each entry is traceable to its
    # own ``__metadata__`` key.
    raw = source_metadata(_stable_metadata(metadata))
    properties = dict(raw["raw_metadata"])  # every value is text
    record_key_claims(
        provenance, "properties", properties, label, location=_location, text=_text
    )

    # No inputs or outputs: a Safetensors file holds weights, not a model
    # signature, and its tensor keys are not inputs.

    return AiModelMetadata(
        format_info=AiModelFormatInfo(
            file_name=model_path.name,
            model_format=AiModelFormat.SAFETENSORS,
            framework=framework,
        ),
        name=name,
        description=description,
        version=version,
        architecture=architecture,
        quantization=quantization,
        parameter_count=parameter_count,
        originators=_originators(metadata, label, provenance),
        license=_license(metadata, label, provenance),
        properties=properties,
        **raw,
        # The keys _stable_metadata cut (every value is a string, so
        # source_metadata keeps every key); cap_entries adds the one past
        # the cap.
        raw_metadata_dropped=len(metadata) - len(raw["raw_metadata"]),
        provenance=provenance,
    )
