# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.value_strength: the one classifier of a stated
value's strength, ``None`` for absent.

See also: tests/core/test_placeholder_words.py (a project's version and
name), tests/extract/test_license_classify.py (the licence classifier
built on it).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

import pitloom
from pitloom.core import claim as cm
from pitloom.core.value_strength import (
    FieldType,
    Stated,
    Strength,
    classify,
    gives_way_to,
    is_placeholder,
    is_real,
    overrides,
    strength_of,
)

_PLACEHOLDER = Strength.PLACEHOLDER
_NONE = Strength.NONE
_REAL = Strength.REAL


@pytest.mark.parametrize(
    ("field_type", "raw", "strength"),
    [
        ("licence", None, None),
        ("licence", "", None),
        ("licence", " \t\n", None),
        ("licence", "NOASSERTION", _PLACEHOLDER),
        ("licence", " unknown ", _PLACEHOLDER),
        ("licence", "None", _NONE),
        ("licence", "MIT", _REAL),
        ("licence", "N/A", _REAL),
        ("version", "UNKNOWN", _PLACEHOLDER),
        ("version", " UNKNOWN\t", _PLACEHOLDER),
        ("version", "unknown", _REAL),
        ("version", "0.0.0", _REAL),
        ("version", "NONE", _REAL),
        ("version", "", None),
        ("name", "UNKNOWN", _PLACEHOLDER),
        ("author", "Unknown", _REAL),
        ("pin", " UNKNOWN ", _PLACEHOLDER),
        ("pin", "unknown", _PLACEHOLDER),  # packaging's === ignores case
        ("pin", "UN\u212aNOWN", _PLACEHOLDER),  # Kelvin sign: str.lower is k
        ("pin", "1.0", _REAL),
        ("email", "UNKNOWN", _PLACEHOLDER),
        ("email", "NONE", _REAL),
        ("url", "UNKNOWN", _PLACEHOLDER),
        ("url", "Unknown", _REAL),
        ("dataset", "N/A", _PLACEHOLDER),
        ("dataset", " NoAssertion ", _PLACEHOLDER),
        ("dataset", "none", _REAL),
        ("dataset", " ", None),
        ("version", 0, _REAL),
        ("version", [], _REAL),
    ],
)
def test_classify(
    field_type: FieldType, raw: object, strength: Strength | None
) -> None:
    """Each row's words, in its letter case, after stripping; empty and
    blank text is absent (``None``); a value that is no text is real."""
    found = classify(field_type, raw)
    expected = None if strength is None else Stated(strength, raw)
    assert found == expected
    assert strength_of(field_type, raw) is strength
    assert is_placeholder(field_type, raw) is (strength is _PLACEHOLDER)
    assert is_real(field_type, raw) is (strength is _REAL)


def test_the_value_is_kept_as_read() -> None:
    stated = classify("licence", " noassertion\n")
    assert stated is not None
    assert stated.value == " noassertion\n"


def test_the_classes_are_the_vocabularys() -> None:
    """Drift guard: the members and ``None`` (absent) are the taxonomy's
    four classes."""
    members = {strength.value for strength in Strength}
    assert members | {cm.STRENGTH_ABSENT} == set(cm.VALUE_STRENGTHS)
    assert cm.STRENGTH_ABSENT not in members


@pytest.mark.parametrize(
    "first",
    ["pitloom.core.value_strength", "pitloom.core.placeholder_words"],
)
def test_imports_in_either_order(first: str) -> None:
    """The classifier imports no Pitloom module, so each order works."""
    others = [
        "pitloom.core.value_strength",
        "pitloom.core.placeholder_words",
        "pitloom.core.dataset_metadata",
        "pitloom.extract._license_classify",
    ]
    order = [first] + [name for name in others if name != first]
    code = "import importlib\n" + "".join(
        f"importlib.import_module({name!r})\n" for name in order
    )
    src = str(Path(pitloom.__file__).resolve().parents[1])
    env = {**os.environ, "PYTHONPATH": src}
    subprocess.run([sys.executable, "-c", code], check=True, env=env)


@pytest.mark.parametrize(
    ("field_type", "held", "other", "gives_way"),
    [
        ("url", "UNKNOWN", "https://example.org", True),
        ("licence", "NOASSERTION", "NONE", True),
        ("url", "UNKNOWN", "UNKNOWN", False),
        ("url", "UNKNOWN", None, False),
        ("url", "UNKNOWN", "  ", False),
        ("url", "https://example.org", "UNKNOWN", False),
        ("url", None, "https://example.org", False),
    ],
)
def test_a_placeholder_gives_way_to_a_claim(
    field_type: FieldType, held: str | None, other: str | None, gives_way: bool
) -> None:
    assert gives_way_to(field_type, held, other) is gives_way


@pytest.mark.parametrize(
    ("new", "held", "takes_place"),
    [
        ("https://example.org/b", "https://example.org/a", True),
        ("https://example.org/b", "UNKNOWN", True),
        ("UNKNOWN", "https://example.org/a", False),
        ("UNKNOWN", "UNKNOWN", True),
        ("UNKNOWN", None, True),
        ("", "https://example.org/a", False),
        ("  ", "UNKNOWN", False),
        ("", None, True),
    ],
)
def test_a_later_value_takes_the_place_of_a_held_one(
    new: str, held: str | None, takes_place: bool
) -> None:
    """An absent value never takes the place of a stated one."""
    assert overrides("url", new, held) is takes_place
