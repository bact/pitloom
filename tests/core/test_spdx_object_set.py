# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.core.spdx_object_set`: its index is the library's,
for every class of the bindings, and the library is left as it is. A new
version of the bindings that indexes otherwise fails here."""

# pylint: disable=missing-function-docstring,protected-access

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core import spdx_object_set as module
from pitloom.core.spdx_object_set import PitloomObjectSet

_CLASSES = sorted(
    {c for c in spdx3.SHACLObject.CLASSES.values() if not c.IS_ABSTRACT},
    key=lambda c: c.__name__,
)


@pytest.fixture(autouse=True)
def _nothing_learnt(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(module, "_types_of", {})
    yield


def _filled(objects: spdx3.SHACLObjectSet, made: list[Any]) -> dict[str, Any]:
    """The state of *objects* once *made* went through each way in and out."""
    objects.missing_ids.update({"urn:x:0", "urn:x:1", "urn:x:gone"})
    for one in made:
        objects.add_index(one)
    states = [_state(objects)]
    for one in made:
        objects.add(one)
    objects.remove(made[0])
    states.append(_state(objects))
    objects.create_index()
    states.append(_state(objects))
    return {str(index): state for index, state in enumerate(states)}


def _state(objects: spdx3.SHACLObjectSet) -> dict[str, Any]:
    held = {key: value.copy() for key, value in vars(objects).items()}
    held["order"] = list(objects.obj_by_type)
    held["first"] = {key: id(value) for key, value in objects.obj_by_id.items()}
    return held


@pytest.mark.parametrize("cls", _CLASSES, ids=lambda c: c.__name__)
def test_the_index_of_each_class_is_that_of_the_library(cls: Any) -> None:
    made = [cls() for _ in range(5)]
    # Two of one id: the first stays; and two of none.
    for one, name in zip(made, ("0", "1", "1"), strict=False):
        one._id = f"urn:x:{name}"
    assert _filled(PitloomObjectSet(), made) == _filled(spdx3.SHACLObjectSet(), made)


def test_each_class_is_asked_of_the_library_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[str] = []
    library = spdx3.SHACLObjectSet.add_index

    def add_index(self: spdx3.SHACLObjectSet, obj: spdx3.SHACLObject) -> None:
        if isinstance(self, PitloomObjectSet):
            asked.append(type(obj).__name__)
        library(self, obj)

    monkeypatch.setattr(spdx3.SHACLObjectSet, "add_index", add_index)
    objects = PitloomObjectSet()
    for cls in _CLASSES:
        for _ in range(3):
            objects.add(cls())
    assert set(asked) == {cls.__name__ for cls in _CLASSES}
    own_type = {name for name in asked if asked.count(name) > 1}
    # An extension has a type for each object, so the library indexes each.
    assert own_type == {
        cls.__name__ for cls in _CLASSES if issubclass(cls, spdx3.SHACLExtensibleObject)
    }


@pytest.mark.parametrize("change", ["field", "id", "entry"])
def test_an_index_of_another_shape_is_left_to_the_library(
    change: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    library = spdx3.SHACLObjectSet.add_index
    calls: list[object] = []

    def add_index(self: Any, obj: spdx3.SHACLObject) -> None:
        library(self, obj)
        calls.append(obj)
        if change == "field":
            self.by_name = {}
        elif change == "id":
            self.obj_by_id["other"] = obj
        else:
            self.obj_by_type["other"] = {(True, obj, "more")}

    monkeypatch.setattr(spdx3.SHACLObjectSet, "add_index", add_index)
    objects = PitloomObjectSet()
    people = [spdx3.Person() for _ in range(3)]
    for person in people:
        objects.add(person)
    assert calls[-2:] == people[1:]


@pytest.mark.parametrize("asked", ["get_type", "get_compact_type"])
def test_a_class_that_types_each_object_is_left_to_the_library(asked: str) -> None:
    """As an extensible object is: two of one class may differ in type."""
    named = type(
        "Named",
        (spdx3.software_Package,),
        {"IS_ABSTRACT": False, asked: lambda self: f"https://example.org/{self.name}"},
    )
    held = [named(spdxId=f"https://example.org/{n}", name=n) for n in ("a", "b")]
    ours, library = PitloomObjectSet(), spdx3.SHACLObjectSet()
    for obj in held:
        ours.add_index(obj)
        library.add_index(obj)
    assert "https://example.org/b" in library.obj_by_type
    assert ours.obj_by_type == library.obj_by_type


def test_an_object_of_no_spdx_class_is_refused_as_the_library_does() -> None:
    with pytest.raises(TypeError, match="SHACLObject"):
        PitloomObjectSet().add_index("x")  # type: ignore[arg-type]


def test_the_library_is_not_changed() -> None:
    assert spdx3.SHACLObjectSet.add_index.__module__.startswith("spdx_python_model")
    assert "add_index" in vars(PitloomObjectSet)
