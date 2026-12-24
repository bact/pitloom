# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a Core ML model's own fields map to Pitloom's, each with its typed
claim: the type of model a ``Type`` member is, a feature as an input or
output, and the properties kept as the file states them.

Each claim says how Pitloom has the value: a field the file stores, read
as it is (``originator``, ``declared``), at its place as a JSON Pointer
into the model's protobuf message (protobuf's JSON field names:
``/description/metadata/author``); a name looked up for a stored code (the
schema's name of the ``Type`` member set: ``derived``, ``code-lookup``,
``declared``).

See also: :mod:`pitloom.extract.ai_model.coreml` (the reader) and
:mod:`pitloom.extract.ai_model.formats.coreml` (what the file says).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Final, overload

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.canonical_json import canonical_json
from pitloom.core.field_origin import json_pointer
from pitloom.core.model_keys import property_key
from pitloom.extract.ai_model._content_claims import (
    record_looked_up,
    record_model_claim,
)
from pitloom.extract.ai_model.coined_words import (
    LINEAR_MODEL,
    SUPPORT_VECTOR_MACHINE,
    TREE_ENSEMBLE,
)
from pitloom.extract.ai_model.formats.coreml import CoremlFeature, CoremlModel
from pitloom.extract.ai_model.formats.coreml_tables import (
    ARRAY_DATA_TYPES,
    COLOR_SPACES,
)

__all__ = [
    "COREMLTOOLS_VERSION_KEY",
    "WEIGHTLESS_MODEL_TYPES",
    "CoremlSource",
    "coreml_properties",
    "description_location",
    "feature_spec",
    "metadata_location",
    "record_type_of_model",
]

#: The ``userDefined`` key naming the ``coremltools`` version that wrote a
#: model.
COREMLTOOLS_VERSION_KEY: Final = "com.github.apple.coremltools.version"

#: The type of model a ``Type`` member is, where Pitloom has a word for it
#: (:mod:`~pitloom.extract.ai_model.coined_words`): a fact the format fixes
#: for the member. Every other member (a neural network, an ML Program, a
#: pipeline, a nearest-neighbour classifier, ...) gives no type.
TYPE_WORDS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "glmRegressor": LINEAR_MODEL,
        "glmClassifier": LINEAR_MODEL,
        "supportVectorRegressor": SUPPORT_VECTOR_MACHINE,
        "supportVectorClassifier": SUPPORT_VECTOR_MACHINE,
        "treeEnsembleRegressor": TREE_ENSEMBLE,
        "treeEnsembleClassifier": TREE_ENSEMBLE,
    }
)

#: The ``Model.Type`` members whose message, by the pinned schema, stores no
#: learned parameters, so a file of one has no parameter count to miss:
#: ``identity`` (``Identity.proto``: an empty message),
#: ``arrayFeatureExtractor`` (the indices it extracts), ``featureVectorizer``
#: (input column names and their sizes), ``normalizer`` (the norm, an
#: enum), ``nonMaximumSuppression`` (the method, class labels, two
#: thresholds and feature names) and ``soundAnalysisPreprocessing`` (its one
#: member, ``vggish``, has "no specific parameter"). Left out where the
#: message holds values fitted to data or other models (``scaler``,
#: ``imputer``, ``oneHotEncoder``, ``dictVectorizer``,
#: ``categoricalMapping``, ``classConfidenceThresholding``, a pipeline), an
#: opaque payload (``customModel``, ``serializedModel``, the Create ML
#: types) or a model in another file (``linkedModel``).
WEIGHTLESS_MODEL_TYPES: Final = frozenset(
    {
        "identity",
        "arrayFeatureExtractor",
        "featureVectorizer",
        "normalizer",
        "nonMaximumSuppression",
        "soundAnalysisPreprocessing",
    }
)

#: ``ArrayDataType`` names as ONNX's reader names a tensor's type (NumPy's).
_ARRAY_DTYPES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "FLOAT16": "float16",
        "FLOAT32": "float32",
        "DOUBLE": "float64",
        "INT8": "int8",
        "INT32": "int32",
    }
)
#: The value type a scalar ``FeatureType`` member fixes, named likewise.
_SCALAR_DTYPES: Final[Mapping[str, str]] = MappingProxyType(
    {"int64Type": "int64", "doubleType": "float64", "stringType": "string"}
)
#: A dictionary's key type and a sequence's element type, named likewise.
_MEMBER_DTYPES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "int64KeyType": "int64",
        "stringKeyType": "string",
        "int64Type": "int64",
        "stringType": "string",
    }
)

#: Each property's place in the file, a JSON Pointer; a property kept in a
#: function's description too is placed by :func:`description_location`.
_PLACES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "specification_version": "/specificationVersion",
        "is_updatable": "/isUpdatable",
        "training_inputs": "/description/trainingInput",
        "functions": "/description/functions",
        "default_function_name": "/description/defaultFunctionName",
    }
)
#: The properties a multi-function model may take from its default
#: function's description: their field there.
_FUNCTION_FIELDS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "states": "state",
        "predicted_feature_name": "predictedFeatureName",
        "predicted_probabilities_name": "predictedProbabilitiesName",
    }
)
#: The prefix of a ``userDefined`` entry's property key.
USER_DEFINED_PREFIX: Final = "user_defined."


@dataclass(frozen=True)
class CoremlSource:
    """What a specification was read from, as its claims and messages name
    it.

    Attributes:
        label: The name of the model: the ``.mlmodel`` file, or the package
            (an ``.mlpackage``) that holds it.
        where: The path of the model as the reader was handed it, which a
            message names.
        model_format: The format of the model.
        member: The specification's POSIX path in the package; ``None`` for
            a ``.mlmodel`` file of its own.
    """

    label: str
    where: str
    model_format: AiModelFormat = AiModelFormat.COREML
    member: str | None = None

    @overload
    def at(self, location: str) -> str: ...
    @overload
    def at(self, location: None) -> str | None: ...
    @overload
    def at(self, location: str | None) -> str | None: ...

    def at(self, location: str | None) -> str | None:
        """Where the value at *location* (a JSON Pointer into the
        specification, ``None`` for no one place) is in the model: after
        the member and ``#`` in a package
        (``Data/com.apple.CoreML/model.mlmodel#/isUpdatable``)."""
        if self.member is None:
            return location
        return self.member if location is None else f"{self.member}#{location}"


def metadata_location(*keys: str) -> str:
    """Where the ``Metadata`` field at *keys* is (``author``;
    ``userDefined``, ``<key>``)."""
    return json_pointer("description", "metadata", *keys)


def description_location(model: CoremlModel, field: str) -> str:
    """Where the description's *field* (``input``, ``state``) of *model*
    is: the top level's, or its default function's."""
    if model.io_function is None:
        return json_pointer("description", field)
    return json_pointer("description", "functions", str(model.io_function), field)


def _array_dtype(data_type: int | None) -> str | None:
    """A multi-array's ``dataType`` as a NumPy-style name; ``None`` for
    ``INVALID`` (0, absent) or a value the schema does not know."""
    name = ARRAY_DATA_TYPES.get(data_type) if data_type is not None else None
    return None if name is None else _ARRAY_DTYPES.get(name)


def _color_space(value: int | None) -> str | None:
    """An image's ``colorSpace`` by name; ``None`` for ``INVALID`` (0,
    absent) or a value the schema does not know."""
    return COLOR_SPACES.get(value) if value else None


def feature_spec(feature: CoremlFeature) -> dict[str, Any]:
    """*feature* as an input or output: its ``name``, ``description``, the
    Core ML ``feature_type`` member (``multiArrayType``, ``imageType``...,
    or ``feature_type_field`` for one the schema does not know) and what that
    member states: a multi-array's (or a state's) ``dtype`` and ``shape``,
    a scalar's ``dtype``, an image's ``width``, ``height`` and
    ``color_space``, a dictionary's ``key_dtype``, a sequence's
    ``element_dtype``, and ``optional``. An image or a dictionary is not
    described as a tensor: the file states none."""
    spec: dict[str, Any] = {}
    if feature.name is not None:
        spec["name"] = feature.name
    if feature.short_description is not None:
        spec["description"] = feature.short_description
    if feature.type_name is not None:
        spec["feature_type"] = feature.type_name
    elif feature.type_number is not None:
        spec["feature_type_field"] = feature.type_number
    dtype = _array_dtype(feature.data_type) or _SCALAR_DTYPES.get(
        feature.type_name or ""
    )
    values: Iterable[tuple[str, Any]] = (
        ("dtype", dtype),
        ("shape", None if feature.shape is None else list(feature.shape)),
        ("width", feature.image_width),
        ("height", feature.image_height),
        ("color_space", _color_space(feature.color_space)),
        ("key_dtype", _MEMBER_DTYPES.get(feature.key_type or "")),
        ("element_dtype", _MEMBER_DTYPES.get(feature.element_type or "")),
        ("optional", feature.optional),
    )
    spec.update((key, value) for key, value in values if value is not None)
    return spec


def _type_location(model: CoremlModel) -> str:
    """Where the ``Type`` member set is: its field, by its name (protobuf's
    JSON form), else by its number."""
    return json_pointer(model.model_type or str(model.model_type_number))


def _values(model: CoremlModel) -> tuple[dict[str, str], dict[str, Any]]:
    """The properties of *model* as text, and their native values."""
    properties: dict[str, str] = {}
    natives: dict[str, Any] = {}
    if model.specification_version is not None:
        properties["specification_version"] = str(model.specification_version)
        natives["specification_version"] = model.specification_version
    if model.model_type is None and model.model_type_number is not None:
        properties["model_type_field"] = str(model.model_type_number)
        natives["model_type_field"] = model.model_type_number
    lists: list[tuple[str, list[Any]]] = [
        ("undeclared_fields", list(model.undeclared_fields)),
        ("states", [feature_spec(f) for f in model.states]),
        ("training_inputs", [feature_spec(f) for f in model.training_inputs]),
        ("functions", list(model.functions)),
    ]
    if len(model.type_members) > 1:
        lists.insert(0, ("type_members", list(model.type_members)))
    for key, listed in lists:
        if listed:
            properties[key] = canonical_json(listed)
            natives[key] = listed
    if model.is_updatable:
        properties["is_updatable"] = "true"
        natives["is_updatable"] = True
    for key, value in (
        ("predicted_feature_name", model.predicted_feature_name),
        ("predicted_probabilities_name", model.predicted_probabilities_name),
        ("default_function_name", model.default_function_name),
    ):
        if value is not None:
            properties[key] = value
    for key, value in model.user_defined:
        properties[USER_DEFINED_PREFIX + key] = value
    return properties, natives


def _location(model: CoremlModel, key: str) -> str | None:
    """Where the property *key* of *model* is; ``None`` for one of several
    top-level fields (the ``Type`` members met, the undeclared fields)."""
    if key.startswith(USER_DEFINED_PREFIX):
        return metadata_location("userDefined", key[len(USER_DEFINED_PREFIX) :])
    if key in _FUNCTION_FIELDS:
        return description_location(model, _FUNCTION_FIELDS[key])
    if key == "model_type_field":
        return _type_location(model)
    return _PLACES.get(key)


def coreml_properties(
    model: CoremlModel, source: CoremlSource, provenance: dict[str, str]
) -> tuple[dict[str, str], dict[str, Any]]:
    """The properties of *model* (read from *source*) as text and their
    native values, each with its claim in *provenance*: the specification
    version, the ``Type`` member's number when the file sets only fields the
    schema does not declare (and every declared member when the file sets
    several), the undeclared field numbers in the ``Type`` range,
    ``isUpdatable`` when set, the state features and training inputs (each
    as :func:`feature_spec`, a JSON list), the predicted feature names, the
    function names and default function of a multi-function model, and
    each ``userDefined`` entry, sorted by key, under
    ``user_defined.<key>``. The member set, by name, is the property
    ``model_type`` (:func:`record_type_of_model`)."""
    properties, natives = _values(model)
    for key in properties:
        location = source.at(_location(model, key))
        record_model_claim(provenance, property_key(key), source.label, location)
    return properties, natives


def record_type_of_model(
    model: CoremlModel,
    source: CoremlSource,
    properties: dict[str, str],
    provenance: dict[str, str],
) -> str | None:
    """The type of model the ``Type`` member set is (:data:`TYPE_WORDS`),
    and the member's name as the property ``model_type``, each with its
    claim: the schema's name looked up for the field set
    (``code-lookup``)."""
    if model.model_type is None:
        return None
    label, location = source.label, source.at(_type_location(model))
    properties["model_type"] = model.model_type
    record_looked_up(provenance, property_key("model_type"), label, location)
    word = TYPE_WORDS.get(model.model_type)
    if word is not None:
        record_looked_up(provenance, "type_of_model", label, location)
    return word
