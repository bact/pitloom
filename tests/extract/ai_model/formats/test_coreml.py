# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The Core ML ``.mlmodel`` header reader on hand-encoded files, one case
per check: proto3 absence, the ``Type`` oneof, features, metadata and its
``userDefined`` map, multi-function models, repeated and merged fields, and
the bounds.

See also: :mod:`pitloom.extract.ai_model.formats.coreml`,
``test_coreml_program.py`` (the ML Program walk) and
``test_coreml_adversarial.py`` (the hostile corpus).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from typing import Any

import pytest

from pitloom.extract.ai_model.formats import LimitExceeded, Limits, Malformed
from pitloom.extract.ai_model.formats.coreml import (
    CoremlFeature,
    CoremlModel,
    read_coreml,
)
from tests.fixtures.coreml_build import (
    description,
    entry,
    feature,
    fixed32,
    lfield,
    metadata,
    model,
    multi_array,
    packed,
    rich,
    vfield,
)

_FLOAT32, _DOUBLE = 65568, 65600


def _read(data: bytes, **limits: int) -> CoremlModel:
    return read_coreml(data, Limits(**limits))


def _inputs(*features: bytes) -> bytes:
    return description(*(lfield(1, f) for f in features))


def _one_input(feature_type: bytes, **limits: int) -> CoremlFeature:
    [found] = _read(model(_inputs(feature("x", feature_type))), **limits).inputs
    return found


def test_the_rich_fixture_reads_as_built() -> None:
    found = _read(rich())
    assert found.specification_version == 7
    assert (found.model_type, found.model_type_number) == ("mlProgram", 502)
    assert found.inputs == (
        CoremlFeature("x", "features", "multiArrayType", 5, _FLOAT32, (1, 4)),
    )
    assert [f.name for f in found.outputs] == ["y"]
    assert (found.short_description, found.version_string) == (
        "A linear layer",
        "1.0.0",
    )
    assert (found.author, found.license) == ("Example Lab", "Apache-2.0")
    assert found.user_defined == (
        ("com.github.apple.coremltools.source", "torch==2.5.0"),
        ("com.github.apple.coremltools.version", "9.0"),
    )
    assert found.ml_program is not None and found.ml_program.shapes == ((8,), (2,))
    assert not found.unread


def test_an_empty_file_states_nothing() -> None:
    found = _read(b"")
    assert set(found._asdict().values()) == {None, ()}


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (vfield(1, 0), None),
        (vfield(1, 4) + vfield(1, 9), 9),
        (vfield(1, (1 << 64) - 1), -1),
        (fixed32(1, 4), None),
    ],
    ids=["zero-is-absent", "last-wins", "negative", "wrong-wire-type"],
)
def test_the_specification_version_is_proto3_last_wins(
    data: bytes, expected: int | None
) -> None:
    assert _read(data).specification_version == expected


@pytest.mark.parametrize(
    ("data", "expected"),
    [(vfield(10, 1), True), (vfield(10, 1) + vfield(10, 0), None)],
    ids=["set", "unset-last"],
)
def test_is_updatable_keeps_its_last_value(data: bytes, expected: bool | None) -> None:
    assert _read(data).is_updatable is expected


@pytest.mark.parametrize(
    ("data", "name", "number", "members", "undeclared"),
    [
        (lfield(900, b""), "identity", 900, (900,), ()),
        (lfield(500, b"") + lfield(502, b""), "mlProgram", 502, (500, 502), ()),
        (lfield(502, b"") + lfield(5000, b"x"), "mlProgram", 502, (502,), (5000,)),
        (lfield(5000, b"") + lfield(5001, b""), None, 5001, (), (5000, 5001)),
        (vfield(500, 1), None, None, (), ()),
    ],
    ids=[
        "empty-member",
        "last-member",
        "undeclared-never-hides",
        "only-undeclared",
        "wrong-wire-type",
    ],
)
def test_the_type_oneof(
    data: bytes,
    name: str | None,
    number: int | None,
    members: tuple[int, ...],
    undeclared: tuple[int, ...],
) -> None:
    found = _read(data)
    assert (found.model_type, found.model_type_number) == (name, number)
    assert (found.type_members, found.undeclared_fields) == (members, undeclared)


def test_type_member_numbers_are_listed_within_their_bound() -> None:
    data = lfield(500, b"") + lfield(5000, b"") + lfield(502, b"")
    found = _read(data, max_coreml_type_members=2)
    assert (found.type_members, found.undeclared_fields) == ((500,), (5000,))
    assert found.model_type == "mlProgram"
    assert found.unread == ("max_coreml_type_members",)


@pytest.mark.parametrize(
    ("feature_type", "expected"),
    [
        (multi_array([1, 3]), {"type_name": "multiArrayType", "shape": (1, 3)}),
        (
            lfield(5, packed(1, [2]) + vfield(2, _DOUBLE) + packed(1, [5])),
            {"shape": (2, 5), "data_type": _DOUBLE},
        ),
        (lfield(5, vfield(1, 7)), {"shape": (7,), "data_type": None}),
        (lfield(5, vfield(1, (1 << 64) - 1)), {"shape": (-1,)}),
        (
            lfield(4, vfield(1, 224) + vfield(2, 160) + vfield(3, 20)),
            {
                "type_name": "imageType",
                "image_width": 224,
                "image_height": 160,
                "color_space": 20,
            },
        ),
        (lfield(6, lfield(2, b"")), {"key_type": "stringKeyType"}),
        (lfield(6, lfield(1, b"") + lfield(2, b"")), {"key_type": "stringKeyType"}),
        (lfield(7, lfield(1, b"")), {"element_type": "int64Type"}),
        (
            lfield(8, lfield(1, packed(1, [1, 8]) + vfield(2, _FLOAT32))),
            {"type_name": "stateType", "shape": (1, 8), "data_type": _FLOAT32},
        ),
        (lfield(8, b""), {"type_name": "stateType", "shape": None}),
        (
            lfield(2, b"") + vfield(1000, 1),
            {"type_name": "doubleType", "optional": True},
        ),
        (
            lfield(1, b"") + lfield(3, b""),
            {"type_name": "stringType", "type_number": 3},
        ),
        (lfield(99, b""), {"type_name": None, "type_number": 99}),
        (
            lfield(99, b"") + lfield(1, b""),
            {"type_name": "int64Type", "type_number": 1},
        ),
        (vfield(5, 1), {"type_name": None, "type_number": None}),
    ],
    ids=[
        "array",
        "array-merged-shape",
        "unpacked-dim",
        "negative-dim",
        "image",
        "dictionary",
        "dictionary-last-key",
        "sequence",
        "state",
        "state-empty",
        "optional",
        "last-member",
        "undeclared",
        "declared-beats-undeclared",
        "wrong-wire-type",
    ],
)
def test_a_feature_type(feature_type: bytes, expected: dict[str, Any]) -> None:
    found = _one_input(feature_type)
    for name, value in expected.items():
        assert getattr(found, name) == value, name


def test_a_feature_type_given_twice_is_merged() -> None:
    data = feature("x", multi_array([2])) + lfield(3, lfield(5, vfield(2, _DOUBLE)))
    [found] = _read(model(_inputs(data))).inputs
    assert (found.shape, found.data_type) == ((2,), _DOUBLE)


def test_a_feature_name_keeps_its_last_value_and_blank_is_absent() -> None:
    data = lfield(1, "a") + lfield(1, "b") + lfield(2, "") + lfield(3, multi_array([1]))
    [found] = _read(model(_inputs(data))).inputs
    assert (found.name, found.short_description) == ("b", None)


@pytest.mark.parametrize(
    ("feature_type", "expected"),
    [
        (lfield(5, fixed32(1, 3) + lfield(9, b"") + packed(1, [3])), {"shape": (3,)}),
        (lfield(1000, b"") + lfield(2000, b"") + lfield(2, b""), {"optional": None}),
        (lfield(8, vfield(1, 3)), {"type_name": "stateType", "shape": None}),
        (lfield(4, lfield(1, b"") + vfield(9, 1)), {"image_width": None}),
        (lfield(6, b""), {"type_name": "dictionaryType", "key_type": None}),
        (lfield(7, vfield(1, 1)), {"type_name": "sequenceType", "element_type": None}),
    ],
    ids=["array", "type", "state", "image", "dictionary", "sequence"],
)
def test_fields_of_another_number_or_wire_type_are_passed_over(
    feature_type: bytes, expected: dict[str, Any]
) -> None:
    found = _one_input(feature_type)
    for name, value in expected.items():
        assert getattr(found, name) == value, name
    data = feature("x", feature_type) + vfield(9, 1) + lfield(9, b"")
    [again] = _read(model(_inputs(data))).inputs
    assert again == found


def test_a_shape_over_its_rank_is_not_read() -> None:
    found = _one_input(multi_array([1, 2, 3]), max_coreml_shape_rank=2)
    assert found.shape is None and found.type_name == "multiArrayType"
    # a later shape field is not read either
    later = lfield(5, packed(1, [1, 2, 3]) + vfield(1, 4))
    assert _one_input(later, max_coreml_shape_rank=2).shape is None


def test_the_work_bound_in_a_shape_refuses_the_file() -> None:
    data = model(_inputs(feature("x", lfield(5, packed(1, list(range(64)))))))
    with pytest.raises(LimitExceeded) as raised:
        _read(data, max_coreml_work=40)
    assert raised.value.bound == "max_coreml_work"


def test_lists_stop_at_their_bound_and_say_so() -> None:
    data = model(_inputs(*(feature(str(i), multi_array([1])) for i in range(3))))
    found = _read(data, max_coreml_features=2)
    assert [f.name for f in found.inputs] == ["0", "1"]
    assert found.unread == ("max_coreml_features",)


def test_the_description_strings_and_lists() -> None:
    data = model(
        description(
            lfield(10, feature("p", multi_array([1]))),
            lfield(11, "label"),
            lfield(12, "probs"),
            lfield(13, feature("s", lfield(8, lfield(1, packed(1, [4]))))),
            lfield(50, feature("t", multi_array([2]))),
        )
    )
    found = _read(data)
    assert [f.name for f in found.outputs] == ["p"]
    assert (found.predicted_feature_name, found.predicted_probabilities_name) == (
        "label",
        "probs",
    )
    assert [f.name for f in found.states] == ["s"]
    assert [f.name for f in found.training_inputs] == ["t"]


def test_a_description_given_twice_is_merged() -> None:
    data = description(lfield(11, "first")) + description(
        lfield(1, feature("x", multi_array([1]))), lfield(11, "last")
    )
    found = _read(data)
    assert [f.name for f in found.inputs] == ["x"]
    assert found.predicted_feature_name == "last"


def test_metadata_strings_and_user_defined_entries() -> None:
    data = description(
        metadata(lfield(1, "about"), lfield(3, "A. Author")),
        metadata(
            lfield(4, "MIT"),
            entry(100, "b", "2"),
            entry(100, "a", "1"),
            entry(100, "b", "3"),
            entry(100, None, "no key"),
            entry(100, "no value", None),
            lfield(100, vfield(1, 5)),
            lfield(100, lfield(1, "k") + vfield(2, 1)),
            lfield(100, lfield(3, "x") + lfield(1, "c") + lfield(2, "4")),
            lfield(9, "another field"),
            vfield(100, 1),
        ),
    )
    found = _read(data)
    assert (found.short_description, found.author, found.license) == (
        "about",
        "A. Author",
        "MIT",
    )
    assert found.version_string is None
    assert found.user_defined == (
        ("", "no key"),
        ("a", "1"),
        ("b", "3"),
        ("c", "4"),
        ("no value", ""),
    )


def test_a_user_defined_entry_over_the_string_cap_is_left_out() -> None:
    data = description(
        metadata(
            entry(100, "k" * 9, "v"), entry(100, "k", "v" * 9), entry(100, "k", "v")
        )
    )
    found = _read(data, max_coreml_string_bytes=8)
    assert found.user_defined == (("k", "v"),)
    assert found.unread == ("max_coreml_string_bytes",)


def test_user_defined_entries_stop_at_their_bound() -> None:
    data = description(metadata(*(entry(100, str(i), "v") for i in range(3))))
    found = _read(data, max_coreml_user_defined=2)
    assert found.user_defined == (("0", "v"), ("1", "v"))
    assert found.unread == ("max_coreml_user_defined",)


def _function(name: str | None, *parts: bytes) -> bytes:
    head = b"" if name is None else lfield(1, name)
    return lfield(20, head + b"".join(parts))


def test_a_multi_function_model_reads_its_default_function() -> None:
    data = description(
        _function(None, lfield(2, feature("nameless", multi_array([1])))),
        _function("a", lfield(2, feature("in_a", multi_array([1])))),
        _function(
            "b",
            lfield(2, feature("in_b", multi_array([1]))),
            lfield(3, feature("out_b", multi_array([1]))),
            lfield(6, feature("state_b", lfield(8, b""))),
            lfield(4, "label_b"),
            lfield(5, "probs_b"),
        ),
        lfield(21, "b"),
    )
    found = _read(data)
    assert found.functions == ("a", "b")
    assert (found.default_function_name, found.io_function) == ("b", 2)
    assert [f.name for f in found.inputs] == ["in_b"]
    assert [f.name for f in found.outputs] == ["out_b"]
    assert [f.name for f in found.states] == ["state_b"]
    assert found.predicted_feature_name == "label_b"
    assert found.predicted_probabilities_name == "probs_b"


@pytest.mark.parametrize(
    ("top", "default"),
    [
        (lfield(1, feature("top", multi_array([1]))), "b"),
        (b"", "missing"),
    ],
    ids=["top-level-lists-win", "no-such-default"],
)
def test_the_top_level_lists_stand_without_a_default_to_take(
    top: bytes, default: str
) -> None:
    data = description(
        top,
        _function("b", lfield(2, feature("in_b", multi_array([1])))),
        lfield(21, default),
    )
    found = _read(data)
    assert found.io_function is None
    assert [f.name for f in found.inputs] == (["top"] if top else [])


@pytest.mark.parametrize(
    ("limits", "unread"),
    [
        ({"max_coreml_string_bytes": 3}, "max_coreml_string_bytes"),
        ({"max_coreml_total_string_bytes": 6}, "max_coreml_total_string_bytes"),
    ],
    ids=["one-string", "all-strings"],
)
def test_a_string_over_a_cap_is_not_read(limits: dict[str, int], unread: str) -> None:
    data = description(metadata(lfield(1, "abc"), lfield(3, "abcd")))
    found = _read(data, **limits)
    assert (found.short_description, found.author) == ("abc", None)
    assert found.unread == (unread,)


def test_a_string_that_is_no_utf8_is_malformed() -> None:
    with pytest.raises(Malformed, match="not UTF-8"):
        _read(description(metadata(lfield(1, b"\xff"))))


@pytest.mark.parametrize(
    ("data", "limits", "bound"),
    [
        (vfield(1, 1) * 5, {"max_coreml_work": 4}, "max_coreml_work"),
        (
            description() * 3,
            {"max_coreml_message_parts": 2},
            "max_coreml_message_parts",
        ),
    ],
    ids=["work", "parts"],
)
def test_a_bound_outside_the_walk_refuses_the_file(
    data: bytes, limits: dict[str, int], bound: str
) -> None:
    with pytest.raises(LimitExceeded) as raised:
        _read(data, **limits)
    assert raised.value.bound == bound
