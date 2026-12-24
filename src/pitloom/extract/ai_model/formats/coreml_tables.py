# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The field numbers and enum values of the Core ML specification that
:mod:`.coreml` reads, and nothing else.

Taken from the ``.proto`` files of apple/coremltools tag ``9.0`` (commit
:data:`SCHEMA_COMMIT`), ``mlmodel/format/``: ``Model.proto`` (``Model``,
``ModelDescription``, ``FunctionDescription``, ``FeatureDescription``,
``Metadata``), ``FeatureTypes.proto`` (``FeatureType`` and its members) and
``MIL.proto`` (the ML Program walk). The tables were generated from the
``.proto`` text and checked equal to the coremltools 9.0 descriptors for
every message listed; the four files are byte-identical on coremltools
``main`` at a207b1a. A newer specification adds members; a reader of this
module reports a number it does not know by its number, never by a guess.

See also: :mod:`pitloom.extract.ai_model.formats.protobuf_wire`.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

SCHEMA_REPOSITORY: Final = "apple/coremltools"
SCHEMA_TAG: Final = "9.0"
SCHEMA_COMMIT: Final = "428d4b2658dfc44194f27f4f36870751be402ff7"

# Model (Model.proto)
MODEL_SPECIFICATION_VERSION: Final = 1
MODEL_DESCRIPTION: Final = 2
MODEL_IS_UPDATABLE: Final = 10
#: The lowest field number of ``Model.Type``; every field below it is a
#: plain field. A length-delimited field numbered from here on that
#: :data:`MODEL_TYPES` does not declare is no member (a later schema may add
#: any field there); the reader lists it by number.
MODEL_TYPE_FIRST: Final = 200

#: ``Model.Type``: field number -> member name.
MODEL_TYPES: Final[Mapping[int, str]] = MappingProxyType(
    {
        200: "pipelineClassifier",
        201: "pipelineRegressor",
        202: "pipeline",
        300: "glmRegressor",
        301: "supportVectorRegressor",
        302: "treeEnsembleRegressor",
        303: "neuralNetworkRegressor",
        304: "bayesianProbitRegressor",
        400: "glmClassifier",
        401: "supportVectorClassifier",
        402: "treeEnsembleClassifier",
        403: "neuralNetworkClassifier",
        404: "kNearestNeighborsClassifier",
        500: "neuralNetwork",
        501: "itemSimilarityRecommender",
        502: "mlProgram",
        555: "customModel",
        556: "linkedModel",
        560: "classConfidenceThresholding",
        600: "oneHotEncoder",
        601: "imputer",
        602: "featureVectorizer",
        603: "dictVectorizer",
        604: "scaler",
        606: "categoricalMapping",
        607: "normalizer",
        609: "arrayFeatureExtractor",
        610: "nonMaximumSuppression",
        900: "identity",
        2000: "textClassifier",
        2001: "wordTagger",
        2002: "visionFeaturePrint",
        2003: "soundAnalysisPreprocessing",
        2004: "gazetteer",
        2005: "wordEmbedding",
        2006: "audioFeaturePrint",
        3000: "serializedModel",
    }
)
#: The ``Model.Type`` member of an ML Program.
ML_PROGRAM: Final = 502

# ModelDescription
DESCRIPTION_INPUT: Final = 1
DESCRIPTION_OUTPUT: Final = 10
DESCRIPTION_PREDICTED_FEATURE_NAME: Final = 11
DESCRIPTION_PREDICTED_PROBABILITIES_NAME: Final = 12
DESCRIPTION_STATE: Final = 13
DESCRIPTION_TRAINING_INPUT: Final = 50
DESCRIPTION_FUNCTIONS: Final = 20
DESCRIPTION_DEFAULT_FUNCTION_NAME: Final = 21
DESCRIPTION_METADATA: Final = 100

# FunctionDescription (specification 9 on)
FUNCTION_NAME: Final = 1
FUNCTION_INPUT: Final = 2
FUNCTION_OUTPUT: Final = 3
FUNCTION_PREDICTED_FEATURE_NAME: Final = 4
FUNCTION_PREDICTED_PROBABILITIES_NAME: Final = 5
FUNCTION_STATE: Final = 6

# FeatureDescription
FEATURE_NAME: Final = 1
FEATURE_SHORT_DESCRIPTION: Final = 2
FEATURE_TYPE: Final = 3

# Metadata: field number -> the name :class:`.coreml.CoremlModel` uses.
METADATA_STRINGS: Final[Mapping[int, str]] = MappingProxyType(
    {1: "short_description", 2: "version_string", 3: "author", 4: "license"}
)
METADATA_USER_DEFINED: Final = 100

#: ``FeatureType.Type``: field number -> member name.
FEATURE_TYPES: Final[Mapping[int, str]] = MappingProxyType(
    {
        1: "int64Type",
        2: "doubleType",
        3: "stringType",
        4: "imageType",
        5: "multiArrayType",
        6: "dictionaryType",
        7: "sequenceType",
        8: "stateType",
    }
)
FEATURE_TYPE_IMAGE: Final = 4
FEATURE_TYPE_MULTI_ARRAY: Final = 5
FEATURE_TYPE_DICTIONARY: Final = 6
FEATURE_TYPE_SEQUENCE: Final = 7
FEATURE_TYPE_STATE: Final = 8
FEATURE_IS_OPTIONAL: Final = 1000

# ArrayFeatureType
ARRAY_SHAPE: Final = 1
ARRAY_DATA_TYPE: Final = 2
#: ``ArrayFeatureType.ArrayDataType``: value -> name.
ARRAY_DATA_TYPES: Final[Mapping[int, str]] = MappingProxyType(
    {
        0: "INVALID_ARRAY_DATA_TYPE",
        65552: "FLOAT16",
        65568: "FLOAT32",
        65600: "DOUBLE",
        131080: "INT8",
        131104: "INT32",
    }
)

# ImageFeatureType
IMAGE_WIDTH: Final = 1
IMAGE_HEIGHT: Final = 2
IMAGE_COLOR_SPACE: Final = 3
#: ``ImageFeatureType.ColorSpace``: value -> name.
COLOR_SPACES: Final[Mapping[int, str]] = MappingProxyType(
    {
        0: "INVALID_COLOR_SPACE",
        10: "GRAYSCALE",
        20: "RGB",
        30: "BGR",
        40: "GRAYSCALE_FLOAT16",
    }
)

#: ``DictionaryFeatureType.KeyType``: field number -> member name.
DICTIONARY_KEY_TYPES: Final[Mapping[int, str]] = MappingProxyType(
    {1: "int64KeyType", 2: "stringKeyType"}
)
#: ``SequenceFeatureType.Type``: field number -> member name.
SEQUENCE_TYPES: Final[Mapping[int, str]] = MappingProxyType(
    {1: "int64Type", 3: "stringType"}
)
#: ``StateFeatureType.Type``: its one member, ``arrayType``.
STATE_ARRAY: Final = 1

# MIL.proto (package CoreML.Specification.MILSpec)
PROGRAM_FUNCTIONS: Final = 2  # map<string, Function>
PROGRAM_ATTRIBUTES: Final = 4  # map<string, Value>
FUNCTION_OPSET: Final = 2
FUNCTION_BLOCK_SPECIALIZATIONS: Final = 3  # map<string, Block>
FUNCTION_ATTRIBUTES: Final = 4  # map<string, Value>
BLOCK_OUTPUTS: Final = 2  # repeated string
BLOCK_OPERATIONS: Final = 3
BLOCK_ATTRIBUTES: Final = 4  # map<string, Value>
OPERATION_TYPE: Final = 1
OPERATION_INPUTS: Final = 2  # map<string, Argument>
OPERATION_OUTPUTS: Final = 3  # repeated NamedValueType
OPERATION_BLOCKS: Final = 4
OPERATION_ATTRIBUTES: Final = 5  # map<string, Value>
NAMED_VALUE_NAME: Final = 1
ARGUMENT_ARGUMENTS: Final = 1  # repeated Argument.Binding
#: ``Argument.Binding``'s oneof ``binding``: ``name`` (a string) and
#: ``value``.
BINDING_NAME: Final = 1
BINDING_VALUE: Final = 2
#: A map entry's key and value.
MAP_KEY: Final = 1
MAP_VALUE: Final = 2
VALUE_TYPE: Final = 2
#: ``Value``'s oneof ``value``: ``immediateValue`` and ``blobFileValue``.
VALUE_IMMEDIATE: Final = 3
VALUE_BLOB_FILE: Final = 5
#: ``ImmediateValue``'s oneof ``value``: ``tensor``, ``tuple``, ``list``,
#: ``dictionary``.
IMMEDIATE_TENSOR: Final = 1
IMMEDIATE_TUPLE: Final = 2
IMMEDIATE_LIST: Final = 3
IMMEDIATE_DICTIONARY: Final = 4
IMMEDIATE_MEMBERS: Final = frozenset({1, 2, 3, 4})
#: ``TupleValue.values``, ``ListValue.values`` and ``DictionaryValue.values``.
CONTAINER_VALUES: Final = 1
#: ``DictionaryValue.KeyValuePair``: key and value, each a ``Value``.
PAIR_KEY: Final = 1
PAIR_VALUE: Final = 2
#: ``ValueType``'s oneof ``type``: ``tensorType``, ``listType``,
#: ``tupleType``, ``dictionaryType``, ``stateType``.
VALUE_TYPE_TENSOR: Final = 1
VALUE_TYPE_MEMBERS: Final = frozenset({1, 2, 3, 4, 5})
TENSOR_DATA_TYPE: Final = 1
TENSOR_RANK: Final = 2
TENSOR_DIMENSIONS: Final = 3
#: ``Dimension``'s oneof ``dimension``: ``constant`` and ``unknown``.
DIMENSION_CONSTANT: Final = 1
DIMENSION_UNKNOWN: Final = 2
CONSTANT_DIMENSION_SIZE: Final = 1
BLOB_FILE_NAME: Final = 1
BLOB_OFFSET: Final = 2
#: The operation type and attribute whose value a parameter count reads.
CONST_OPERATION: Final = b"const"
CONST_VALUE_ATTRIBUTE: Final = b"val"
#: The type prefix of coremltools' operations that build a weight from
#: compressed data at load time (``constexpr_lut_to_dense``,
#: ``constexpr_affine_dequantize``, ``constexpr_blockwise_shift_scale``...):
#: a coremltools naming convention of the MIL opsets, not a field of
#: ``MIL.proto``.
COMPRESSED_OPERATION_PREFIX: Final = b"constexpr_"
