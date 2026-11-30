# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Drift guard against the real bindings, run only where coremltools is
installed (it is no Pitloom dependency): the reader's field tables equal
the descriptors of coremltools' generated classes, and every fixture reads
as ``Model_pb2.Model.ParseFromString`` reads it, field by field, the ML
Program's constant tensors included.

See also: ``test_coreml.py`` (the same values, as literals, run everywhere).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import math
from typing import Any

import pytest

from pitloom.core.model_parameters import tensor_elements
from pitloom.extract.ai_model.formats import Limits
from pitloom.extract.ai_model.formats import coreml_tables as t
from pitloom.extract.ai_model.formats.coreml import CoremlFeature, read_coreml
from tests.extract.ai_model.formats.protobuf_builders import COREML_FIXTURES

pytestmark = pytest.mark.platform  # reads fixture files

model_pb2: Any = pytest.importorskip("coremltools.proto.Model_pb2")
mil_pb2: Any = pytest.importorskip("coremltools.proto.MIL_pb2")
feature_types_pb2: Any = pytest.importorskip("coremltools.proto.FeatureTypes_pb2")

_FIXTURES = sorted(p.name for p in COREML_FIXTURES.glob("*.mlmodel"))


def _oneof(message: Any, name: str) -> dict[int, str]:
    return {f.number: f.name for f in message.DESCRIPTOR.oneofs_by_name[name].fields}


def _number(message: Any, name: str) -> int:
    return int(message.DESCRIPTOR.fields_by_name[name].number)


def test_the_tables_are_the_bindings_descriptors() -> None:
    assert dict(t.MODEL_TYPES) == _oneof(model_pb2.Model, "Type")
    assert dict(t.FEATURE_TYPES) == _oneof(feature_types_pb2.FeatureType, "Type")
    assert dict(t.DICTIONARY_KEY_TYPES) == _oneof(
        feature_types_pb2.DictionaryFeatureType, "KeyType"
    )
    assert dict(t.SEQUENCE_TYPES) == _oneof(
        feature_types_pb2.SequenceFeatureType, "Type"
    )
    array = feature_types_pb2.ArrayFeatureType
    assert dict(t.ARRAY_DATA_TYPES) == {
        v.number: v.name
        for v in array.DESCRIPTOR.enum_types_by_name["ArrayDataType"].values
    }
    image = feature_types_pb2.ImageFeatureType
    assert dict(t.COLOR_SPACES) == {
        v.number: v.name
        for v in image.DESCRIPTOR.enum_types_by_name["ColorSpace"].values
    }
    numbers = {
        t.MODEL_SPECIFICATION_VERSION: (model_pb2.Model, "specificationVersion"),
        t.MODEL_DESCRIPTION: (model_pb2.Model, "description"),
        t.MODEL_IS_UPDATABLE: (model_pb2.Model, "isUpdatable"),
        t.DESCRIPTION_FUNCTIONS: (model_pb2.ModelDescription, "functions"),
        t.DESCRIPTION_DEFAULT_FUNCTION_NAME: (
            model_pb2.ModelDescription,
            "defaultFunctionName",
        ),
        t.METADATA_USER_DEFINED: (model_pb2.Metadata, "userDefined"),
        t.FUNCTION_PREDICTED_PROBABILITIES_NAME: (
            model_pb2.FunctionDescription,
            "predictedProbabilitiesName",
        ),
        t.FEATURE_IS_OPTIONAL: (feature_types_pb2.FeatureType, "isOptional"),
        t.DESCRIPTION_STATE: (model_pb2.ModelDescription, "state"),
        t.DESCRIPTION_TRAINING_INPUT: (model_pb2.ModelDescription, "trainingInput"),
        t.FUNCTION_STATE: (model_pb2.FunctionDescription, "state"),
        t.FUNCTION_BLOCK_SPECIALIZATIONS: (mil_pb2.Function, "block_specializations"),
        t.PROGRAM_ATTRIBUTES: (mil_pb2.Program, "attributes"),
        t.FUNCTION_ATTRIBUTES: (mil_pb2.Function, "attributes"),
        t.BLOCK_ATTRIBUTES: (mil_pb2.Block, "attributes"),
        t.OPERATION_INPUTS: (mil_pb2.Operation, "inputs"),
        t.ARGUMENT_ARGUMENTS: (mil_pb2.Argument, "arguments"),
        t.BINDING_VALUE: (mil_pb2.Argument.Binding, "value"),
        t.IMMEDIATE_DICTIONARY: (mil_pb2.Value.ImmediateValue, "dictionary"),
        t.CONTAINER_VALUES: (mil_pb2.TupleValue, "values"),
        t.OPERATION_ATTRIBUTES: (mil_pb2.Operation, "attributes"),
        t.VALUE_BLOB_FILE: (mil_pb2.Value, "blobFileValue"),
        t.TENSOR_RANK: (mil_pb2.TensorType, "rank"),
        t.BLOB_OFFSET: (mil_pb2.Value.BlobFileValue, "offset"),
    }
    assert {n: _number(m, f) for n, (m, f) in numbers.items()} == {
        n: n for n in numbers
    }
    assert min(t.MODEL_TYPES) == t.MODEL_TYPE_FIRST
    immediate = mil_pb2.Value.ImmediateValue
    assert t.IMMEDIATE_CONTAINERS == {
        _number(immediate, name) for name in ("tuple", "list", "dictionary")
    }
    assert {
        _number(m, "values") for m in (mil_pb2.ListValue, mil_pb2.DictionaryValue)
    } == {t.CONTAINER_VALUES}
    pair = mil_pb2.DictionaryValue.KeyValuePair
    assert t.DICTIONARY_PAIR_VALUES == {_number(pair, "key"), _number(pair, "value")}


def _feature(binding: Any) -> CoremlFeature:
    """A binding's ``FeatureDescription`` as the reader returns one."""
    kind = binding.type.WhichOneof("Type")
    array = None
    if kind == "multiArrayType":
        array = binding.type.multiArrayType
    elif kind == "stateType":
        array = binding.type.stateType.arrayType
    image = binding.type.imageType if kind == "imageType" else None
    return CoremlFeature(
        name=binding.name or None,
        short_description=binding.shortDescription or None,
        type_name=kind,
        type_number=None
        if kind is None
        else _number(feature_types_pb2.FeatureType, kind),
        data_type=(array.dataType or None) if array is not None else None,
        shape=(tuple(array.shape) or None) if array is not None else None,
        image_width=(image.width or None) if image is not None else None,
        image_height=(image.height or None) if image is not None else None,
        color_space=(image.colorSpace or None) if image is not None else None,
        key_type=(
            binding.type.dictionaryType.WhichOneof("KeyType")
            if kind == "dictionaryType"
            else None
        ),
        element_type=(
            binding.type.sequenceType.WhichOneof("Type")
            if kind == "sequenceType"
            else None
        ),
        optional=binding.type.isOptional or None,
    )


def _names_a_blob(value: Any) -> bool:
    """Whether a binding's ``Value``, or one nested in it, names a blob."""
    if value.WhichOneof("value") == "blobFileValue":
        return True
    held = value.immediateValue
    kind = held.WhichOneof("value") if value.HasField("immediateValue") else None
    if kind in ("tuple", "list"):
        return any(_names_a_blob(v) for v in getattr(held, kind).values)
    if kind == "dictionary":
        return any(
            _names_a_blob(p.key) or _names_a_blob(p.value)
            for p in held.dictionary.values
        )
    return False


def _compressed(spec: Any) -> bool:
    """Whether the binding's ML Program has a ``constexpr_`` operation, or a
    blob anywhere but in a ``const`` operation's ``val``."""
    program = spec.mlProgram
    values = list(program.attributes.values())
    stack = []
    for function in program.functions.values():
        values.extend(function.attributes.values())
        stack.extend(function.block_specializations.values())
    while stack:
        block = stack.pop()
        values.extend(block.attributes.values())
        for op in block.operations:
            stack.extend(op.blocks)
            if op.type.startswith("constexpr_"):
                return True
            values.extend(
                v for k, v in op.attributes.items() if op.type != "const" or k != "val"
            )
            for argument in op.inputs.values():
                values.extend(
                    b.value for b in argument.arguments if b.HasField("value")
                )
    return any(_names_a_blob(v) for v in values)


def _program(spec: Any) -> tuple[int, int, int, int]:
    """Blobs (distinct), their elements, immediates and their elements of
    the binding's ML Program ``const`` operations."""
    blobs: dict[tuple[str, int], int] = {}
    immediates: list[int] = []

    def elements(value: Any) -> int:
        return math.prod(d.constant.size for d in value.type.tensorType.dimensions)

    for function in spec.mlProgram.functions.values():
        stack = [function.block_specializations[function.opset]]
        while stack:
            for op in stack.pop().operations:
                stack.extend(op.blocks)
                if op.type != "const" or "val" not in op.attributes:
                    continue
                value = op.attributes["val"]
                if value.WhichOneof("value") == "blobFileValue":
                    blob = value.blobFileValue
                    blobs.setdefault((blob.fileName, blob.offset), elements(value))
                else:
                    immediates.append(elements(value))
    return len(blobs), sum(blobs.values()), len(immediates), sum(immediates)


@pytest.mark.parametrize("name", _FIXTURES)
def test_a_fixture_reads_as_the_bindings_parse_it(name: str) -> None:
    data = (COREML_FIXTURES / name).read_bytes()
    spec = model_pb2.Model()
    spec.ParseFromString(data)
    found = read_coreml(data, Limits())
    desc, meta = spec.description, spec.description.metadata
    kind = spec.WhichOneof("Type")
    assert found.specification_version == (spec.specificationVersion or None)
    assert found.is_updatable == (spec.isUpdatable or None)
    assert (found.model_type, found.model_type_number) == (
        kind,
        None if kind is None else _number(model_pb2.Model, kind),  # tiny: none
    )
    assert found.inputs == tuple(_feature(f) for f in desc.input)
    assert found.outputs == tuple(_feature(f) for f in desc.output)
    assert found.states == tuple(_feature(f) for f in desc.state)
    assert found.training_inputs == tuple(_feature(f) for f in desc.trainingInput)
    assert found.predicted_feature_name == (desc.predictedFeatureName or None)
    assert found.predicted_probabilities_name == (
        desc.predictedProbabilitiesName or None
    )
    assert (
        found.short_description,
        found.version_string,
        found.author,
        found.license,
    ) == (
        meta.shortDescription or None,
        meta.versionString or None,
        meta.author or None,
        meta.license or None,
    )
    assert found.user_defined == tuple(sorted(meta.userDefined.items()))
    assert found.functions == tuple(f.name for f in desc.functions)
    if kind != "mlProgram":
        assert found.ml_program is None
        return
    assert found.ml_program is not None
    counted = found.ml_program
    assert counted.weights_outside_const is _compressed(spec)
    if counted.weights_outside_const:
        assert counted.blob_shapes == counted.immediate_shapes == ()
        return
    assert _program(spec) == (
        len(counted.blob_shapes),
        sum(tensor_elements(s) for s in counted.blob_shapes),
        len(counted.immediate_shapes),
        sum(tensor_elements(s) for s in counted.immediate_shapes),
    )
