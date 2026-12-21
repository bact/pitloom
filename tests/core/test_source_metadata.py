# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :func:`pitloom.core.source_metadata.source_metadata`: a model
file's own metadata as every reader records it.

See also: :mod:`tests.core.test_ai_metadata` (the model name helpers),
:mod:`tests.core.test_scalar_text` (the scalar spelling) and
:mod:`tests.assemble.test_source_metadata_annotation` (every reader's
annotation).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

import pytest

import pitloom
from pitloom.core.source_metadata import (
    SOURCE_METADATA_MAX_DEPTH,
    record_scalar_property,
    source_metadata,
)


@pytest.mark.parametrize(
    ("value", "expected", "value_type"),
    [
        (True, "true", "boolean"),
        (9.999999974752427e-07, "9.999999974752427e-7", "float"),
        (2**63 + 1, "9223372036854775809", "integer"),
        ("1.5", "1.5", None),
        (("a", 1), ["a", "1"], None),
        (
            {"out": [0.5, False, None, True, 1e-7]},
            {"out": ["0.5", "false", "null", "true", "1e-7"]},
            None,
        ),
        ({1: "x"}, {"1": "x"}, None),
        ({True: 1, 1e-7: 2, None: 3}, {"true": "1", "1e-7": "2", "null": "3"}, None),
        (2**3000, "<integer of 3001 bits>", None),  # no integer text to type
        ([], [], None),
        (
            [float("nan"), float("-inf"), 2**63 + 1, b"x"],
            ["NaN", "-INF", "9223372036854775809", "b'x'"],
            None,
        ),
        (b"x", "b'x'", None),
        (Decimal("1.10"), "1.10", None),  # str(): no scalar_text spelling
    ],
    ids=[
        "bool",
        "float",
        "big-int",
        "str",
        "tuple",
        "nested",
        "int-key",
        "scalar-keys",
        "huge-int",
        "empty",
        "odd",
        "bytes",
        "decimal",
    ],
)
def test_source_metadata_keeps_collections_and_makes_scalars_text(
    value: object, expected: object, value_type: str | None
) -> None:
    """A scalar, top-level or inside a collection, is its ``scalar_text``
    (``None`` inside a collection ``null``); only a top-level non-string
    scalar is typed."""
    raw = source_metadata({"k": value})
    assert raw["raw_metadata"] == {"k": expected}
    assert raw["raw_metadata_types"] == ({"k": value_type} if value_type else {})


def test_source_metadata_leaves_out_a_key_without_a_value() -> None:
    raw = source_metadata({"a": None, "b": "1"}, {"c": None})
    assert raw == {"raw_metadata": {"b": "1"}, "raw_metadata_types": {}}


def test_source_metadata_types_a_native_scalar_held_as_text() -> None:
    """A native scalar in the second map types the key its text holds."""
    properties: dict[str, str] = {"n": "", "s": "x"}
    natives: dict[str, object] = {}
    record_scalar_property(properties, natives, "n", 25)
    assert properties == {"n": "25", "s": "x"}
    raw = source_metadata(properties, natives)
    assert raw == {
        "raw_metadata": {"n": "25", "s": "x"},
        "raw_metadata_types": {"n": "integer"},
    }


def _nested(depth: int, leaf: object = "x") -> object:
    value: object = leaf
    for _ in range(depth):
        value = [value]
    return value


@pytest.mark.parametrize(
    "depth",
    [SOURCE_METADATA_MAX_DEPTH, SOURCE_METADATA_MAX_DEPTH + 1, 1000, 5000],
    ids=["at-bound", "over-bound", "1000", "5000"],
)
def test_source_metadata_collapses_a_hostile_nesting(depth: int) -> None:
    """A nesting over the bound is cut to text, never a RecursionError."""
    value = source_metadata({"k": _nested(depth)})["raw_metadata"]["k"]
    kept = 0
    while isinstance(value, list):
        assert len(value) == 1
        value, kept = value[0], kept + 1
    assert kept == min(depth, SOURCE_METADATA_MAX_DEPTH)
    assert isinstance(value, str)
    if depth == SOURCE_METADATA_MAX_DEPTH:
        assert value == "x"
    elif depth == SOURCE_METADATA_MAX_DEPTH + 1:
        assert value == '["x"]'
    else:  # JSON text, or a marker where even that nests too deeply
        assert value.strip("[]") == '"x"' or value == (
            f"<nested over {SOURCE_METADATA_MAX_DEPTH} levels>"
        )


def test_a_collection_over_the_bound_is_its_canonical_json_text() -> None:
    leaf = {"b": [1, 1e-7, float("nan")], "a": True}
    value = source_metadata({"k": _nested(SOURCE_METADATA_MAX_DEPTH, leaf)})
    text = value["raw_metadata"]["k"]
    for _ in range(SOURCE_METADATA_MAX_DEPTH):
        text = text[0]
    assert text == '{"a":true,"b":[1,1e-7,"NaN"]}'


def test_source_metadata_collection_keeps_its_place_in_the_text_map() -> None:
    properties = {"a": "1", "labels": '["x", "y"]', "b": "2"}
    merged = source_metadata(properties, {"labels": ("x", "y"), "extra": ["z"]})[
        "raw_metadata"
    ]
    assert list(merged) == ["a", "labels", "b", "extra"]
    assert merged["labels"] == ["x", "y"]
    assert properties["labels"] == '["x", "y"]'  # the input is not changed


_SOURCE_FIELDS = ("raw_metadata", "raw_metadata_types")


def test_no_model_metadata_call_sets_the_source_metadata_fields_by_hand() -> None:
    """``raw_metadata`` and ``raw_metadata_types`` come only from splatting
    :func:`source_metadata`, so the two can never drift apart."""
    root = Path(pitloom.__file__).parent
    calls = [
        (path.relative_to(root).as_posix(), node)
        for path in root.rglob("*.py")
        for node in ast.walk(ast.parse(path.read_bytes()))
        if isinstance(node, ast.Call)
        and getattr(node.func, "id", getattr(node.func, "attr", None))
        == "AiModelMetadata"
    ]
    splatted = [
        where for where, node in calls if any(kw.arg is None for kw in node.keywords)
    ]
    assert len(splatted) >= 10  # every reader; the scan is not vacuous
    by_hand = [
        f"{where}:{node.lineno}"
        for where, node in calls
        if any(kw.arg in _SOURCE_FIELDS for kw in node.keywords)
    ]
    assert not by_hand


# The one module that may assign them after construction: the entry cap,
# which keeps the two in step (cap_entries).
_SOURCE_FIELD_STORES_ALLOWED = frozenset({"extract/ai_model/limits.py"})


def test_no_code_assigns_the_source_metadata_fields_by_hand() -> None:
    """Nor does any code set them later (``meta.raw_metadata = ...``),
    outside the entry cap."""
    root = Path(pitloom.__file__).parent
    stores = [
        (path.relative_to(root).as_posix(), node.lineno)
        for path in root.rglob("*.py")
        for node in ast.walk(ast.parse(path.read_bytes()))
        if isinstance(node, ast.Attribute)
        and isinstance(node.ctx, ast.Store)
        and node.attr in _SOURCE_FIELDS
    ]
    assert {where for where, _ in stores} == _SOURCE_FIELD_STORES_ALLOWED
