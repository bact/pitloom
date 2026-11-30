# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""How a Core ML model's own fields map to Pitloom's: the type of model a
``Type`` member is, a feature as an input or output, the ``coremltools``
version that wrote the file, and the properties kept verbatim.

See also: :mod:`pitloom.extract.ai_model.coreml` (the adapter that uses
them) and :mod:`pitloom.extract.ai_model.formats.coreml` (what the file
says).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Any, Final

from pitloom.core.canonical_json import canonical_json
from pitloom.extract.ai_model._stated_text import stated_text
from pitloom.extract.ai_model.formats.coreml import CoremlFeature, CoremlModel
from pitloom.extract.ai_model.formats.coreml_tables import (
    ARRAY_DATA_TYPES,
    COLOR_SPACES,
)

__all__ = [
    "COREMLTOOLS_VERSION_KEY",
    "MODEL_TYPE_LABELS",
    "PROPERTY_FIELDS",
    "USER_DEFINED_FIELD",
    "USER_DEFINED_PREFIX",
    "WEIGHTLESS_MODEL_TYPES",
    "coremltools_version",
    "feature_spec",
    "model_properties",
    "states_field",
]

#: The ``userDefined`` key naming the ``coremltools`` version that wrote
#: a model: the key a compiled model's ``metadata.json`` also carries
#: (:func:`pitloom.extract.ai_model.directory_formats.compiled_metadata_facts`).
COREMLTOOLS_VERSION_KEY: Final = "com.github.apple.coremltools.version"

#: The type of model each ``Model.Type`` member is, in Pitloom's words: a
#: fact the format fixes. An ML Program is a graph of neural-network
#: operations (``MIL.proto``), as ONNX's is. A member that names no kind of
#: model (``customModel``, ``linkedModel``, the private ``serializedModel``)
#: has no label.
MODEL_TYPE_LABELS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "pipelineClassifier": "pipeline classifier",
        "pipelineRegressor": "pipeline regressor",
        "pipeline": "pipeline",
        "glmRegressor": "generalised linear regressor",
        "supportVectorRegressor": "support vector regressor",
        "treeEnsembleRegressor": "tree ensemble regressor",
        "neuralNetworkRegressor": "neural network regressor",
        "bayesianProbitRegressor": "Bayesian probit regressor",
        "glmClassifier": "generalised linear classifier",
        "supportVectorClassifier": "support vector classifier",
        "treeEnsembleClassifier": "tree ensemble classifier",
        "neuralNetworkClassifier": "neural network classifier",
        "kNearestNeighborsClassifier": "k-nearest neighbours classifier",
        "neuralNetwork": "neural network",
        "itemSimilarityRecommender": "item similarity recommender",
        "mlProgram": "neural network",
        "classConfidenceThresholding": "class confidence thresholding",
        "oneHotEncoder": "one-hot encoder",
        "imputer": "imputer",
        "featureVectorizer": "feature vectoriser",
        "dictVectorizer": "dictionary vectoriser",
        "scaler": "scaler",
        "categoricalMapping": "categorical mapping",
        "normalizer": "normaliser",
        "arrayFeatureExtractor": "array feature extractor",
        "nonMaximumSuppression": "non-maximum suppression",
        "identity": "identity",
        "textClassifier": "text classifier",
        "wordTagger": "word tagger",
        "visionFeaturePrint": "Vision feature print",
        "soundAnalysisPreprocessing": "sound analysis preprocessing",
        "gazetteer": "gazetteer",
        "wordEmbedding": "word embedding",
        "audioFeaturePrint": "audio feature print",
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


def coremltools_version(user_defined: Mapping[str, object]) -> str | None:
    """The ``coremltools`` version a model's ``userDefined`` metadata
    states (:data:`COREMLTOOLS_VERSION_KEY`, stripped), ``None`` when
    blank or of another type; the rule
    :func:`~pitloom.extract.ai_model.directory_formats.compiled_metadata_facts`
    applies to a compiled model's ``userDefinedMetadata`` too."""
    return stated_text(user_defined.get(COREMLTOOLS_VERSION_KEY))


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


#: Each property's place in the file, for its provenance.
PROPERTY_FIELDS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "specification_version": "specificationVersion",
        "model_type": "Type",
        "model_type_field": "Type",
        "type_members": "Type",
        "undeclared_fields": "Model",
        "is_updatable": "isUpdatable",
        "training_inputs": "description.trainingInput",
        "predicted_feature_name": "description.predictedFeatureName",
        "predicted_probabilities_name": "description.predictedProbabilitiesName",
        "functions": "description.functions.name",
        "default_function_name": "description.defaultFunctionName",
    }
)
#: The prefix of a ``userDefined`` entry's property key, and its place.
USER_DEFINED_PREFIX: Final = "user_defined."
USER_DEFINED_FIELD: Final = "description.metadata.userDefined."


def model_properties(model: CoremlModel) -> tuple[dict[str, str], dict[str, Any]]:
    """The properties of *model* and their native values (for
    :func:`~pitloom.core.ai_metadata.source_metadata`): the specification
    version, the ``Type`` member (by name, or by field number when the file
    sets only fields the schema does not declare; every member when the file
    sets several), the undeclared field numbers in the ``Type`` range,
    ``isUpdatable`` when set, the state features and training inputs (each
    as :func:`feature_spec`, a JSON list), the predicted feature names, the
    function names and default function of a multi-function model, and each
    ``userDefined`` entry, sorted by key, under ``user_defined.<key>``.
    Where the states come from is the adapter's (:func:`states_field`)."""
    properties: dict[str, str] = {}
    natives: dict[str, Any] = {}
    if model.specification_version is not None:
        properties["specification_version"] = str(model.specification_version)
        natives["specification_version"] = model.specification_version
    if model.model_type is not None:
        properties["model_type"] = model.model_type
    elif model.model_type_number is not None:
        properties["model_type_field"] = str(model.model_type_number)
        natives["model_type_field"] = model.model_type_number
    lists: list[tuple[str, list[Any]]] = [
        ("undeclared_fields", list(model.undeclared_fields)),
        ("states", [feature_spec(f) for f in model.states]),
        ("training_inputs", [feature_spec(f) for f in model.training_inputs]),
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
    if model.functions:
        properties["functions"] = canonical_json(list(model.functions))
        natives["functions"] = list(model.functions)
    for key, value in model.user_defined:
        properties[USER_DEFINED_PREFIX + key] = value
    return properties, natives


def states_field(model: CoremlModel) -> str:
    """Where *model*'s state features are in the file: the top-level
    ``description.state``, or the default function's."""
    if model.io_function is None:
        return "description.state"
    return "description.functions.state"
