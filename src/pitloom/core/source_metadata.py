# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model file's own metadata as a reader records it, and the entry caps.

The text and collection shape of
:attr:`~pitloom.core.ai_metadata.AiModelMetadata.raw_metadata`
(:func:`source_metadata`), the per-field entry cap of one model
(:data:`MAX_MODEL_ENTRIES`) and the cap a model warning names.

See also: :mod:`pitloom.core.ai_metadata` for the model metadata
dataclasses these helpers fill.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any, TypedDict

from pitloom.core.canonical_json import canonical_json
from pitloom.core.internal_error import reraise_internal
from pitloom.core.scalar_text import key_text, scalar_text, scalar_type, text_type
from pitloom.messages.files import Cap

# Nesting levels of a collection kept as JSON in raw_metadata; a deeper part
# becomes its JSON text, so a hostile nesting never exhausts the stack in
# this walk or in the canonical serialisation of the SBOM.
SOURCE_METADATA_MAX_DEPTH = 32

#: Most entries kept per list or map of one model (inputs, outputs,
#: hyperparameters, properties, raw metadata). A real model has tens to a
#: few hundreds; the first ones stay: in file order, or in key order for
#: Safetensors ``__metadata__``, which the library returns in no fixed order.
#: Applied by :func:`pitloom.extract.ai_model.limits.cap_entries`; here so
#: the annotation can name it without importing the readers.
MAX_MODEL_ENTRIES = 1000

#: :data:`MAX_MODEL_ENTRIES` as a model warning names it.
MODEL_ENTRIES_CAP = Cap(MAX_MODEL_ENTRIES, "entry", "per-field")


def model_cap(cap: Cap, fmt: str) -> Cap:
    """*cap* naming a model as every model warning does,
    ``FORMAT=<fmt> FILE=<path>`` (:attr:`~pitloom.messages.files.Cap.model_format`);
    *cap* names its file. The same cap again for a model already named."""
    return replace(cap, model_format=fmt)


def value_text(value: Any) -> str:
    """*value*, not ``None``, as text: a string or a scalar its
    :func:`~pitloom.core.scalar_text.scalar_text`, anything else
    ``str(value)``."""
    if isinstance(value, str) or scalar_type(value) is not None:
        return scalar_text(value)
    return str(value)


def source_element_text(value: Any) -> str:
    """A scalar inside a collection as text: ``None`` as ``null``; anything
    else its :func:`value_text` (``true``, ``1``, ``1e-7``, ``NaN``), as
    the collection's :func:`~pitloom.core.canonical_json.canonical_json`
    text spells it too."""
    return "null" if value is None else value_text(value)


def _collection_text(value: Any) -> str:
    """*value*, a collection nested too deeply to keep, as its JSON text."""
    try:
        return canonical_json(value)
    except (RecursionError, TypeError, ValueError) as exc:
        reraise_internal(exc)
        return f"<nested over {SOURCE_METADATA_MAX_DEPTH} levels>"


def _source_collection(value: Any, depth: int) -> Any:
    """A collection element of :func:`source_metadata_value`, *depth* levels
    inside the top-level collection."""
    if not isinstance(value, (Mapping, list, tuple)):
        return source_element_text(value)
    if depth >= SOURCE_METADATA_MAX_DEPTH:
        return _collection_text(value)
    if isinstance(value, Mapping):
        return {
            key_text(key): _source_collection(item, depth + 1)
            for key, item in value.items()
        }
    return [_source_collection(item, depth + 1) for item in value]


def source_metadata_value(value: Any) -> Any:
    """*value* as
    :attr:`~pitloom.core.ai_metadata.AiModelMetadata.raw_metadata` holds it.

    *value* is not ``None`` (:func:`source_metadata` leaves such a key
    out). A mapping becomes a dict and a list or tuple a list; any other
    value becomes its :func:`value_text`, the text a reader puts in
    ``properties``. Inside a collection every
    scalar is text too (:func:`source_element_text`), and every key its
    :func:`~pitloom.core.scalar_text.key_text`. A collection over
    :data:`SOURCE_METADATA_MAX_DEPTH` levels down is its JSON text. A
    number or a boolean is never kept as one: it is never computed on, and
    a JSON number would widen a float32 or round an integer above 2**53.
    """
    if isinstance(value, (Mapping, list, tuple)):
        return _source_collection(value, 0)
    return value_text(value)


def record_scalar_property(
    properties: dict[str, str], natives: dict[str, Any], key: str, value: Any
) -> None:
    """Record scalar *value* under *key*: its
    :func:`~pitloom.core.scalar_text.scalar_text` in *properties*, the value
    itself in *natives*, which a reader hands to :func:`source_metadata` so
    the key is typed."""
    properties[key] = scalar_text(value)
    natives[key] = value


class SourceMetadata(TypedDict):
    """What :func:`source_metadata` returns: the two
    :class:`~pitloom.core.ai_metadata.AiModelMetadata` fields it sets,
    keyed by their names, so a reader passes them as
    ``AiModelMetadata(..., **source_metadata(...))`` and never sets either
    by hand."""

    raw_metadata: dict[str, Any]
    raw_metadata_types: dict[str, str]


def source_metadata(
    items: Mapping[str, Any], natives: Mapping[str, Any] | None = None
) -> SourceMetadata:
    """A reader's
    :attr:`~pitloom.core.ai_metadata.AiModelMetadata.raw_metadata` and
    :attr:`~pitloom.core.ai_metadata.AiModelMetadata.raw_metadata_types`:
    *items* (usually its ``properties``) with each key of *natives* set to
    that native value (a list, a mapping, or a scalar the properties hold as
    text), every value through :func:`source_metadata_value`.

    A key of *natives* keeps its place in *items*; one not in *items*
    comes after them. A key whose value is ``None`` is left out: the file
    holds no value for it. The types map each key whose value is a
    non-string scalar to its :func:`~pitloom.core.scalar_text.text_type`,
    so a reader hands over the native value of every key it wants typed.
    """
    merged = dict(items)
    merged.update(natives or {})
    metadata: dict[str, Any] = {}
    value_types: dict[str, str] = {}
    for key, value in merged.items():
        if value is None:
            continue
        metadata[key] = source_metadata_value(value)
        kind = text_type(value)
        if kind is not None:
            value_types[key] = kind
    return SourceMetadata(raw_metadata=metadata, raw_metadata_types=value_types)
