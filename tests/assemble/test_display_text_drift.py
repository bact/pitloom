# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The properties the display escape covers, held against the SPDX 3.0.1
bindings: every string and URI property of each element type escaped (a
build's model elements, a fragment's) and of the objects they hold inline
is escaped, by the escape of its kind, or is listed as not escaped with why.

See also: test_display_text_escape.py (the build), and
test_fragments_display_text.py (a fragment merge).
"""

# pylint: disable=missing-function-docstring,protected-access

from __future__ import annotations

import inspect
from typing import Any

import pytest
from spdx_python_model.bindings.v3_0_1 import model as spdx_model

from pitloom.assemble.spdx3 import _display_text
from pitloom.assemble.spdx3._display_text import escape_element_display_text
from pitloom.assemble.spdx3._display_text_elements import ESCAPED_TYPES
from pitloom.core.untrusted_text import (
    escape_display_controls,
    escape_display_controls_in_iri,
    escape_display_controls_in_json,
)

_RLO = "\u202e"
#: Inline objects with no text of their own to show: an extension has no
#: known shape, an energy consumption holds numbers and enumerations.
_NOT_WALKED = frozenset({"extension", "ai_energyConsumption"})
#: A string in the model that holds a URL: escaped as one.
_URLS_BY_USE = frozenset(
    {("externalRef", "locator"), ("simplelicensing_customIdToUri", "value")}
)


def _kind(prop: Any) -> tuple[Any, bool]:
    """The property's type (a list's item type) and whether it is a list."""
    kind = prop.prop if prop.prop is not None else prop.reg()
    if isinstance(kind, spdx_model.ListProp):
        return kind.prop, True
    return kind, False


def _strings(cls: type, seen: set[type]) -> dict[tuple[str, ...], tuple[bool, bool]]:
    """Each string property of *cls* and of the objects it holds inline, by
    path (the list property, then the entry's): ``(is a URI, is a list)``."""
    found: dict[tuple[str, ...], tuple[bool, bool]] = {}
    seen.add(cls)
    for name, prop in cls._OBJ_PY_PROPS.items():  # type: ignore[attr-defined]
        kind, is_list = _kind(prop)
        if isinstance(kind, spdx_model.StringProp):
            found[(name,)] = (isinstance(kind, spdx_model.AnyURIProp), is_list)
        elif isinstance(kind, spdx_model.ObjectProp) and name not in _NOT_WALKED:
            held = [
                c
                for c in vars(spdx_model).values()
                if inspect.isclass(c)
                and issubclass(c, kind.cls)
                and not issubclass(c, spdx_model.Element)
            ]
            for inline in held:
                for path, shape in _strings(inline, set(seen)).items():
                    found[(name,) + path] = shape
    return found


def _every_string() -> dict[tuple[str, ...], tuple[bool, bool]]:
    found: dict[tuple[str, ...], tuple[bool, bool]] = {}
    for cls in vars(spdx_model).values():
        if inspect.isclass(cls) and issubclass(cls, ESCAPED_TYPES):
            found.update(_strings(cls, set()))
    return found


def _table() -> dict[tuple[str, ...], tuple[Any, bool]]:
    """The escape's own tables, by the same path."""
    table: dict[tuple[str, ...], tuple[Any, bool]] = {
        (name,): (escape, is_list) for name, escape, is_list in _display_text._FIELDS
    }
    held = {**_display_text._ENTRY_FIELDS, **_display_text._OBJECT_FIELDS}
    assert len(held) == len(_display_text.PROPERTIES) - len(_display_text._FIELDS) - 1
    for parent, fields in held.items():
        for name, escape, is_list in fields:
            table[(parent, name)] = (escape, is_list)
    return table


def test_every_string_property_is_escaped_by_its_kind_or_listed() -> None:
    strings = _every_string()
    table = _table()
    assert {("name",), ("externalRef", "locator"), ("ai_metric", "key")} <= set(strings)
    assert ("creationInfo", "comment") in strings
    read = {path: shape for path, shape in strings.items() if len(path) <= 2}
    assert read == strings  # no string nested deeper than an entry
    not_escaped = {p for p in strings if p[-1] in _display_text.NOT_ESCAPED}
    assert set(table) == set(strings) - not_escaped
    assert {p[-1] for p in not_escaped} == set(_display_text.NOT_ESCAPED)
    for path, (escape, is_list) in table.items():
        is_uri, binding_list = strings[path]
        assert is_list == binding_list, path
        if is_uri or path in _URLS_BY_USE:
            assert escape is escape_display_controls_in_iri, path
        elif path != ("ai_informationAboutApplication",):  # JSON text
            assert escape is escape_display_controls, path
    json_escape = table[("ai_informationAboutApplication",)][0]
    assert json_escape is escape_display_controls_in_json


def _sample(is_uri: bool) -> str:
    return f"https://h.example/{_RLO}" if is_uri else f"t{_RLO}"


@pytest.mark.parametrize(
    "cls",
    [c for c in ESCAPED_TYPES if not c.IS_ABSTRACT],  # type: ignore[attr-defined]
    ids=lambda c: c.__name__,
)
def test_no_property_set_raw_is_left_raw(cls: type) -> None:
    """Every property the bindings let a test set, on a real element."""
    element = cls(spdxId="urn:x#e")
    expected: set[str] = set()
    for (name, *rest), (is_uri, is_list) in _strings(cls, set()).items():
        if name in _display_text.NOT_ESCAPED or rest:
            continue
        value: Any = _sample(is_uri)
        try:
            setattr(element, name, [value] if is_list else value)
        except ValueError:  # the bindings check its shape: no control fits
            continue
        expected.add(name)
    assert {"name", "comment"} <= expected
    assert escape_element_display_text(element) == sorted(expected)
    for name in expected:
        assert _RLO not in "".join(getattr(element, name))
