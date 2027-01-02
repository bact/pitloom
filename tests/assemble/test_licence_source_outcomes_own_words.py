# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A licence file in words of its own where none is concluded: its source outcome says
that it was seen and gave none, on each route, for a dependency
and for an AI model.

See also: tests/assemble/test_licence_source_outcomes.py (one per reason).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom
from tests import _installed_dependency as dep
from tests._licence_outcomes import outcomes_of
from tests._license_graph import license_targets
from tests._root_licence import (
    MIT_TEXT,
    ROUTES,
    Sources,
    graph_of_sbom,
    main_package,
)
from tests._wheel_models import safetensors_bytes

pytestmark = [pytest.mark.platform, pytest.mark.usefixtures("licenseid_db_path")]

_MIT = Sources('license = "MIT"\n', "License-Expression: MIT\n")
_NAMES = [
    "License :: Public Domain",
    "License :: OSI Approved :: BSD License",
    "License :: OSI Approved :: GNU General Public License (GPL)",
]
#: The metadata alone leaves the licence open.
_SEVERAL = Sources(
    f"classifiers = {json.dumps(_NAMES)}\n",
    "".join(f"Classifier: {name}\n" for name in _NAMES),
)
#: Too few words to compare with a licence, and enough.
_SHORT = b"Acme terms\n\nYou may look at this software. You may not redistribute it.\n"
_OWN = (
    _SHORT + b"All other rights are reserved by Acme Corporation of Springfield.\n" * 4
)
_COMMONS = (
    b'"Commons Clause" License Condition v1.0\n\nThe Software is provided to you by the'
    b" Licensor under the License, as defined below, subject to the following"
    b" condition.\n\nWithout limiting other conditions in the License, the grant of"
    b" rights under the License will not include, and the License does not grant to"
    b" you, the right to Sell the Software.\n\n" + MIT_TEXT
)
_LIMITED = MIT_TEXT + b"\nNot for commercial use.\n"
#: The words of docutils' COPYING.rst.
_DEDICATED = (
    b"Dedicator recognizes that, once placed in the public domain, the Work may be"
    b" freely reproduced, distributed, transmitted, used, modified, built upon, or"
    b" otherwise exploited by anyone for any purpose, commercial or non-commercial, and"
    b" in any way.\n\nThis tool is based on United States law"
    b" and may not be applicable outside the US.\n\n* tools/emacs/rst.el\n\n  Copyright"
    b" 2003 by Ann\n  Released under the terms of the GNU General Public License"
    b" version 3 or later.\n"
)
_NAMES_NONE = (
    "Outcome: inconclusive | Reason: names-no-license | Reason-Class: inconclusive"
)
_NO_MATCH = "Outcome: inconclusive | Reason: no-match | Reason-Class: inconclusive"


def _conflicts(graph: list[dict[str, Any]], package: str) -> list[list[str]]:
    held = [
        json.loads(e["statement"])
        for e in graph
        if e["type"] == "Annotation" and e["subject"] == package
    ]
    return [
        [one["value"] for one in each["candidate"]]
        for each in held
        if each["kind"] == "conflict"
    ]


def _graph_of(
    route: str, tmp: Path, sources: Sources, monkeypatch: pytest.MonkeyPatch
) -> tuple[list[dict[str, Any]], str]:
    """The graph of a package of *sources* on *route*, and the package's id."""
    if route != "dependency":
        graph = ROUTES[route](tmp, sources)
        return graph, main_package(graph)
    site = dep.install(tmp / "site", sources.headers, sources.files)
    monkeypatch.syspath_prepend(str(site))
    graph = dep.library_graph(tmp)
    return graph, dep.package_id(graph)


@pytest.mark.parametrize("route", [*ROUTES, "dependency"])
@pytest.mark.parametrize(
    ("stated", "text", "expected"),
    [
        (_MIT, _OWN, _NO_MATCH),
        (_MIT, _SHORT, _NAMES_NONE),
        (_MIT, _COMMONS, _NO_MATCH),
        (_MIT, _LIMITED, f"{_NO_MATCH} | Note: MIT, with further terms"),
        (_SEVERAL, _OWN, _NO_MATCH),
        (_SEVERAL, _SHORT, _NAMES_NONE),
    ],
    ids="own short commons-clause limited metadata-open metadata-open-short".split(),
)
def test_a_file_in_own_words_is_recorded(
    route: str,
    stated: Sources,
    text: bytes,
    expected: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sources = stated._replace(files={"LICENSE": text})
    graph, package = _graph_of(route, tmp_path, sources, monkeypatch)
    (found,) = outcomes_of(graph, package)
    assert found.endswith(f"| {expected}")
    assert "LICENSE |" in found


@pytest.mark.parametrize(
    ("text", "expected"),
    [(_COMMONS, _NO_MATCH), (_LIMITED, f"{_NO_MATCH} | Note: MIT, with further terms")],
    ids=["commons-clause", "limited"],
)
def test_a_file_of_a_model_is_recorded(
    tmp_path: Path, text: bytes, expected: str
) -> None:
    """Beside the licence of its card."""
    (tmp_path / "m.safetensors").write_bytes(safetensors_bytes())
    (tmp_path / "README.md").write_bytes(b"---\nlicense: isc\n---\n")
    (tmp_path / "LICENSE").write_bytes(text)
    graph = graph_of_sbom(generate_model_sbom(tmp_path, enrich=True))
    (model,) = [e["spdxId"] for e in graph if e["type"] == "ai_AIPackage"]
    (found,) = [one for one in outcomes_of(graph, model) if "LICENSE" in one]
    assert found.endswith(f"| {expected}")
    assert license_targets(graph, ("hasDeclaredLicense",)) == ["ISC"]
    assert not license_targets(graph, ("hasConcludedLicense",))


def test_a_dependency_with_a_licence_concluded_has_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only a file that is beside an open licence: a list of authors is none."""
    files = {"LICENSE": MIT_TEXT, "AUTHORS": b"Ann\nBob\n"}
    sources = _SEVERAL._replace(files=files)
    graph, package = _graph_of("dependency", tmp_path, sources, monkeypatch)
    assert outcomes_of(graph, package) == []


@pytest.mark.parametrize("route", [*ROUTES, "dependency"])
def test_a_notice_beside_a_dedication_is_read(
    route: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``commercial or non-commercial`` allows both, so that the notice counts."""
    sources = _SEVERAL._replace(files={"COPYING.rst": _DEDICATED})
    graph, package = _graph_of(route, tmp_path, sources, monkeypatch)
    (values,) = _conflicts(graph, package)
    assert values[-1] == "GPL-3.0-or-later"
