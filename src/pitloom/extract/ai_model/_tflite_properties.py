# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The properties of a TensorFlow Lite model and the typed claim of each.

Each property's claim says how Pitloom has it: a value the file stores,
read as it is (``originator``, ``declared``); a count Pitloom made by
walking every element (``derived``, ``element-count``, ``measured``); the
length a vector's head states, its elements not each read
(``stated-count``, ``declared``); a name looked up for a stored code
(``derived``, ``code-lookup``, ``declared``). A list kept to its first
:data:`~pitloom.core.source_metadata.MAX_MODEL_ENTRIES` entries (the
signatures' input and output names: that many of them all together) is
said once (``over-cap``) and its claim says ``Change: cut``.

See also: :mod:`pitloom.extract.ai_model.tflite` (the reader) and
:mod:`pitloom.extract.ai_model.formats.tflite` (what the file says).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import Any, Final

from pitloom.core import claim as cm
from pitloom.core.canonical_json import canonical_json
from pitloom.core.legacy_entry import record_claim
from pitloom.core.model_keys import INPUT_KEY, OUTPUT_KEY, property_key
from pitloom.core.source_metadata import (
    MAX_MODEL_ENTRIES,
    MODEL_ENTRIES_CAP,
    record_scalar_property,
)
from pitloom.extract.ai_model._content_claims import (
    content_source,
    cut_claim,
    from_stated_claim,
    measured_claim,
    model_claim,
    pointer_location,
    stated_count_claim,
)
from pitloom.extract.ai_model.formats.tflite import (
    CUSTOM,
    MODEL_METADATA,
    TfliteModel,
)
from pitloom.extract.ai_model.formats.tflite_tables import TENSOR_TYPES
from pitloom.messages.files import warn_over_cap

__all__ = [
    "MODEL_METADATA_KEYS",
    "metadata_location",
    "tflite_properties",
]

log = logging.getLogger(__name__)

#: The ``TFLITE_METADATA`` fields kept as properties, under its name.
MODEL_METADATA_KEYS: Final = (
    "name",
    "description",
    "version",
    "author",
    "license",
    "min_parser_version",
)

_READ = "read"
_COUNTED = "counted"
_STATED_COUNT = "stated-count"
_LOOKED_UP = "looked-up"

#: Each property: where in the file it is, and how Pitloom has it.
_PROPERTY_CLAIMS: Final[dict[str, tuple[str, str]]] = {
    "schema_version": ("/version", _READ),
    "subgraph_count": ("/subgraphs", _COUNTED),
    "tensor_count": ("subgraphs.tensors", _COUNTED),
    "buffer_count": ("/buffers", _STATED_COUNT),
    "weight_buffer_count": ("subgraphs.tensors.buffer", _COUNTED),
    "min_runtime_version": ("min_runtime_version", _READ),
    "operator": ("operator_codes.builtin_code", _LOOKED_UP),
    "custom_operator": ("operator_codes.custom_code", _READ),
    "tensor_type": ("subgraphs.tensors.type", _LOOKED_UP),
    "metadata_name": ("metadata.name", _READ),
    "signature_def": ("/signature_defs", _READ),
    "description": ("/description", _READ),
}


def metadata_location(key: str) -> str:
    """Where the Model Metadata field *key* is: the ``TFLITE_METADATA``
    buffer, ``#`` and its field as a JSON Pointer."""
    return pointer_location(MODEL_METADATA, key)


def _claim(key: str, label: str, location: str, how: str) -> cm.Claim:
    """The claim of the property *key*, at *location* of the file *label*,
    had *how*."""
    field = property_key(key)
    source = content_source(label, location)
    if how == _COUNTED:
        return measured_claim(field, source, cm.TECHNIQUE_ELEMENT_COUNT)
    if how == _STATED_COUNT:
        return stated_count_claim(field, source)
    if how == _LOOKED_UP:
        return from_stated_claim(field, source, cm.TECHNIQUE_CODE_LOOKUP)
    return model_claim(field, label, location)


# pylint: disable-next=too-few-public-methods
class _Lists:
    """The lists of one model's properties, each kept to its first
    :data:`MAX_MODEL_ENTRIES` entries: the properties whose value was cut,
    and the lists cut, each named once."""

    def __init__(self) -> None:
        self.cut: list[str] = []
        self.named: list[str] = []

    def first(
        self,
        values: Iterable[Any],
        key: str,
        part: str = "",
        most: int = MAX_MODEL_ENTRIES,
    ) -> list[Any]:
        """The first *most* (at most :data:`MAX_MODEL_ENTRIES`) of
        *values*, the list *part* of the property *key* (``""``: the whole
        value); both noted as cut when some are left out."""
        kept = list(values)
        if len(kept) > most:
            del kept[most:]
            if key not in self.cut:
                self.cut.append(key)
            name = property_key(f"{key}.{part}" if part else key)
            if name not in self.named:
                self.named.append(name)
        return kept


def _operator_names(model: TfliteModel, lists: _Lists) -> tuple[list[str], list[str]]:
    """The built-in operators the model uses (by name, a number the schema
    does not know as its number) and its custom operators' names, each
    sorted, once."""
    builtins = {code.builtin_name or str(code.builtin) for code in model.operator_codes}
    customs = {
        code.custom_code
        for code in model.operator_codes
        if code.builtin == CUSTOM and code.custom_code
    }
    return (
        lists.first(sorted(builtins), "operator"),
        lists.first(sorted(customs), "custom_operator"),
    )


def _signatures(model: TfliteModel, lists: _Lists) -> list[dict[str, Any]]:
    """The signature definitions: key, subgraph and the names of its
    inputs and outputs; the signatures cut as the other lists are, and
    their names to :data:`MAX_MODEL_ENTRIES` of them all together (one
    total, as the reader reads them)."""
    found = []
    left = MAX_MODEL_ENTRIES
    for signature in lists.first(model.signatures, "signature_def"):
        inputs = lists.first(signature.inputs, "signature_def", INPUT_KEY, left)
        left -= len(inputs)
        outputs = lists.first(signature.outputs, "signature_def", OUTPUT_KEY, left)
        left -= len(outputs)
        found.append(
            {
                "key": signature.key,
                "subgraph_index": signature.subgraph_index,
                INPUT_KEY: inputs,
                OUTPUT_KEY: outputs,
            }
        )
    return found


def _type_key(number: int) -> str:
    """A ``TensorType`` as a key of the type histogram: the schema's name,
    a number it does not know as its number."""
    return TENSOR_TYPES[number] if 0 <= number < len(TENSOR_TYPES) else str(number)


def tflite_properties(
    model: TfliteModel,
    label: str,
    provenance: dict[str, str],
    where: str,
) -> tuple[dict[str, str], dict[str, Any]]:
    """The properties of *model* (the file *label*, at the path *where*)
    as text and their native values, each with its claim in *provenance*;
    one ``over-cap`` warning naming *where* for every list cut short. The
    raw ``Model.description`` and the Model Metadata's fields are the
    caller's (:func:`record_property`)."""
    properties: dict[str, str] = {}
    natives: dict[str, Any] = {}
    lists = _Lists()
    scalars: list[tuple[str, Any]] = [
        ("schema_version", model.version),
        ("subgraph_count", len(model.subgraphs)),
        ("tensor_count", model.tensor_count),
        ("buffer_count", model.buffer_count),
    ]
    if model.weights is not None:
        scalars.append(("weight_buffer_count", len(model.weights)))
    for key, value in scalars:
        record_scalar_property(properties, natives, key, value)
    if model.min_runtime_version is not None:
        properties["min_runtime_version"] = model.min_runtime_version
    operators, customs = _operator_names(model, lists)
    values: dict[str, Any] = {
        "operator": operators,
        "custom_operator": customs,
        "tensor_type": {_type_key(n): count for n, count in model.tensor_types},
        "metadata_name": lists.first(
            (name or "" for name in model.metadata_names), "metadata_name"
        ),
        "signature_def": _signatures(model, lists),
    }
    for key, value in values.items():
        if value:
            natives[key] = value
            properties[key] = canonical_json(value)
    for key in properties:
        record_property(provenance, key, label)
    for key in lists.cut:
        record_claim(provenance, cut_claim(_property_claim(key, label)))
    if lists.named:
        outcome = f"the first {MAX_MODEL_ENTRIES} kept in " + ", ".join(lists.named)
        warn_over_cap(log, MODEL_ENTRIES_CAP, where, outcome)
    return properties, natives


def _property_claim(key: str, label: str) -> cm.Claim:
    """The claim of the property *key* of the file *label*: a Model
    Metadata field read at its place, else as :data:`_PROPERTY_CLAIMS`
    says."""
    prefix = MODEL_METADATA + "."
    if key.startswith(prefix):
        return model_claim(
            property_key(key), label, metadata_location(key[len(prefix) :])
        )
    location, how = _PROPERTY_CLAIMS[key]
    return _claim(key, label, location, how)


def record_property(provenance: dict[str, str], key: str, label: str) -> None:
    """Record in *provenance* the claim of the property *key* of the file
    *label* (:func:`_property_claim`)."""
    record_claim(provenance, _property_claim(key, label))
