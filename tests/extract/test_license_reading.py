# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for :mod:`pitloom.extract._license_reading`: the statements read
from what the readers carry.

See also: tests/extract/project/test_stated_licences.py (the carrying).
"""

from __future__ import annotations

from typing import Any

import pytest

from pitloom.core.claim import SourceRef
from pitloom.core.stated_licence import StatedLicence
from pitloom.extract import _license_reading as reading
from pitloom.extract._license_statement import NO_MATCH, NOT_READ
from tests._licence_route_readers import MIT


def test_each_licence_is_read_alone_with_its_source() -> None:
    header = SourceRef(label="PKG-INFO", location="License", container="demo")
    keys = SourceRef(label="setup.cfg", location=("a", "b"))
    file, whole = SourceRef(label="COPYING"), SourceRef(label="NOTES")
    found = reading.read_licences(
        [
            StatedLicence("mit", header),
            StatedLicence("BSD License", keys),
            StatedLicence(MIT.decode(), file, is_file=True),
            # Too short for a licence body: a file is not read, a value names none.
            StatedLicence("Terms", file, is_file=True),
            StatedLicence("Terms", whole),
        ]
    )
    assert found.sources == (header, keys, file, file, whole)
    assert [(s.label, s.path, s.expression, s.outcome) for s in found.statements] == [
        ("PKG-INFO License", None, "MIT", "id"),
        ("setup.cfg a b", None, None, NO_MATCH),
        ("COPYING", "COPYING", "MIT", "id"),
        ("COPYING", "COPYING", None, NOT_READ),
        ("NOTES", None, None, NO_MATCH),
    ]


@pytest.mark.parametrize(
    ("names", "expression", "written"),
    [
        (["MIT License"], "MIT", "MIT License"),
        # how they combine is not known, so together they are no licence
        (
            ["MIT License", "ISC License (ISCL)"],
            None,
            "ISC License (ISCL), MIT License",
        ),
        (["BSD License"], None, "BSD License"),
    ],
    ids=["one", "several", "family"],
)
def test_the_classifiers_of_a_source_are_one_statement(
    names: list[str], expression: str | None, written: str
) -> None:
    listed = tuple(f"License :: OSI Approved :: {name}" for name in names)
    stated = StatedLicence(listed, SourceRef(label="METADATA", location="Classifier"))
    (statement,) = reading.read_licences([stated]).statements
    assert (statement.label, statement.expression, statement.written) == (
        "METADATA Classifier",
        expression,
        written,
    )


@pytest.mark.parametrize("count", [0, 1, 2])
def test_several_licences_are_read_beside_one_another(
    monkeypatch: pytest.MonkeyPatch, count: int
) -> None:
    asked: list[Any] = []
    monkeypatch.setattr(
        reading,
        "read_statement",
        lambda *_a, beside_stated: asked.append(beside_stated),
    )
    given = [StatedLicence("MIT", SourceRef(label=str(n))) for n in range(count)]
    # A reading of nothing is no statement, and leaves no source.
    assert reading.read_licences(given) == ((), ())
    assert asked == [count > 1] * count
