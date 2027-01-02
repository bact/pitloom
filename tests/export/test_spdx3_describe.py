# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""An element or value named in a message: by type, id and name, never as a
Python object repr, so the message is the same on every run."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.export.spdx3_describe import (
    describe_graph_element,
    describe_value,
    property_names,
)

_ID = "https://x/1#Package-1"


def _package(**fields: Any) -> spdx3.software_Package:
    return spdx3.software_Package(**fields)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (lambda: _package(spdxId=_ID, name="p"), f"software_Package {_ID} 'p'"),
        (lambda: spdx3.Agent(spdxId=_ID), f"Agent {_ID}"),
        (
            lambda: spdx3.Hash(algorithm=spdx3.HashAlgorithm.sha256, hashValue="ab"),
            "Hash(algorithm='https://spdx.org/rdf/3.0.1/terms/Core/HashAlgorithm/"
            "sha256', hashValue='ab')",
        ),
        (lambda: _package(name="p"), "software_Package(name='p')"),
        (lambda: ["a", 1], "['a', 1]"),
        (
            lambda: datetime(2026, 1, 1, tzinfo=timezone.utc),
            "2026-01-01 00:00:00+00:00",
        ),
    ],
    ids=["element", "no-name", "no-id", "element-no-id", "list", "scalar"],
)
def test_describe_value(value: Any, expected: str) -> None:
    assert describe_value(value()) == expected


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        (
            {"type": "software_File", "spdxId": _ID, "name": "a.py"},
            f"software_File {_ID} 'a.py'",
        ),
        ({"name": ["x"]}, "unknown <no spdxId>"),
    ],
)
def test_describe_graph_element(element: dict[str, Any], expected: str) -> None:
    assert describe_graph_element(element) == expected


def test_property_names_are_those_of_the_objects_own_class() -> None:
    """Asked again, and after a class it derives from."""
    made = [spdx3.software_Package(), spdx3.ai_AIPackage(), spdx3.Hash()] * 2
    for obj in made:
        declared = [name for name, _, _ in obj.property_keys() if name]
        assert property_names(obj) == tuple(declared)
    assert len({property_names(obj) for obj in made}) == 3


def test_a_property_of_one_object_is_no_name_of_its_class() -> None:
    """An extension of a type the bindings do not know, as they read it."""
    first = spdx3.extension_Extension("https://example.org/A")
    first["https://example.org/own"] = "x"
    assert [name for name, _, _ in first.property_keys()] == ["_id", None]
    assert property_names(first) == ("_id",)
    assert property_names(spdx3.extension_Extension("https://example.org/B")) == (
        "_id",
    )
