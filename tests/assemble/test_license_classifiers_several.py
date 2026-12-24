# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Several ``License ::`` classifiers: each is a declared licence of its own
and none is concluded, as the list does not say how they combine; identical
for a project and for a dependency's installed copy or PyPI record.

See also: :mod:`tests.assemble.test_license_elements_classifier` (the
cross-surface parity table) and :mod:`pitloom.extract._license_root_list`.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from tests._code_records import coded
from tests._license_graph import dependency_graph, license_targets
from tests._spdx3_validate import assert_spdx3_valid

_MIT = "License :: OSI Approved :: MIT License"
_APACHE = "License :: OSI Approved :: Apache Software License"
#: Names with "or" and "and", which are no operator between licences.
_GPL = "License :: OSI Approved :: GNU General Public License v2 or later (GPLv2+)"
_HPND = "License :: OSI Approved :: Historical Permission Notice and Disclaimer (HPND)"
_PARENT = "License :: OSI Approved"
#: "MIT License" is read as the id ``MIT``; "Apache Software License" names no
#: one id, so it stays a text.
_EACH = ["Apache Software License", "MIT"]

_SOURCES: dict[str, Callable[[list[str]], Any]] = {
    "dependency-installed": lambda found: dependency_graph(
        {}, classifiers=found, offline=True
    ),
    "dependency-pypi": lambda found: dependency_graph(None, {"classifiers": found}),
}


@pytest.mark.parametrize("source", list(_SOURCES))
@pytest.mark.parametrize(
    ("found", "declared", "concluded"),
    [
        ([_MIT, _APACHE], _EACH, []),
        ([_APACHE, _MIT, _APACHE], _EACH, []),
        ([_PARENT, _MIT], ["MIT"], ["MIT"]),  # a trove parent is a category
        ([_PARENT], [], []),  # alone too: as if no classifier
        ([_MIT, _GPL], ["GPL-2.0-or-later", "MIT"], []),
        ([_HPND, _MIT], ["HPND", "MIT"], []),
        ([_MIT, "License :: MIT"], ["MIT"], ["MIT"]),  # one, spelt twice
        ([_MIT, _MIT + " :: X"], ["X"], []),  # a licence's own trove child
    ],
    ids=[
        "two",
        "a-repeat",
        "a-parent",
        "a-parent-alone",
        "or",
        "and",
        "a-spelling",
        "a-child",
    ],
)
def test_a_dependencys_classifiers_are_each_declared(
    source: str,
    found: list[str],
    declared: list[str],
    concluded: list[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _SOURCES[source](found)
    assert license_targets(graph, ("hasDeclaredLicense",)) == declared
    assert license_targets(graph, ("hasConcludedLicense",)) == concluded
    codes = [code for code, _ in coded(caplog)]
    assert codes == ["license-ambiguous"] * (len(declared) > 1)


def test_one_warning_per_set_of_classifiers(caplog: pytest.LogCaptureFixture) -> None:
    """The same set warns once per process; another set warns again."""
    other = "License :: OSI Approved :: BSD License"
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        for found in ([_MIT, _APACHE], [_APACHE, _MIT], [_MIT, other]):
            _SOURCES["dependency-installed"](found)
    assert len(caplog.records) == 2


def test_a_project_with_several_classifiers(tmp_path: Path) -> None:
    """End to end: a relationship per name, no expression that joins them,
    and a valid document."""
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n'
        f"classifiers = {json.dumps([_MIT, _APACHE])}\n",
        encoding="utf-8",
    )
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "__init__.py").write_text("", encoding="utf-8")
    text = generate_project_sbom(tmp_path, offline=True)
    graph: list[dict[str, Any]] = json.loads(text)["@graph"]
    assert license_targets(graph, ("hasDeclaredLicense",)) == _EACH
    assert license_targets(graph, ("hasConcludedLicense",)) == []
    assert " AND " not in text
    document = next(e for e in graph if e["type"] == "SpdxDocument")
    assert "simpleLicensing" in document["profileConformance"]
    sbom = tmp_path / "sbom.json"
    sbom.write_text(text, encoding="utf-8")
    assert_spdx3_valid(sbom)
