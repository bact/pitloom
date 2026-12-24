# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the SBOM says of a dependency's licence from its PyPI record, the
fallback of its installed copy.

See also: test_dependency_licences.py (the installed copy).
"""

from __future__ import annotations

import json
import logging
from typing import Any

import pytest

from pitloom.assemble.spdx3.deps_pypi import _extract_pypi_license
from pitloom.extract._dependency_licences import read_dependency_licences
from tests._installed_dependency import BSD, MIT, package_id
from tests._license_graph import dependency_graph
from tests._root_licence import APACHE_TEXT, Said, said

pytestmark = pytest.mark.usefixtures("licenseid_db_path")

_SOLE = (["MIT"], ["MIT"], "sole-statement")


def _trove(line: str) -> str:
    return line.removeprefix("Classifier: ").strip()


def _pypi(**info: Any) -> dict[str, Any]:
    return {"classifiers": [], **info}


@pytest.mark.parametrize(
    ("installed", "info", "expected"),
    [
        # one statement in two records is one statement
        (
            {"License": "MIT"},
            _pypi(license="MIT"),
            _SOLE,
        ),
        # the installed copy names a licence: its PyPI record is not asked
        (
            {"License": "MIT"},
            _pypi(license="Apache-2.0"),
            _SOLE,
        ),
        (
            {"License": "UNKNOWN"},
            _pypi(license_expression="MIT"),
            _SOLE,
        ),
        (
            None,
            _pypi(license="MIT License"),
            _SOLE,
        ),
        (
            None,
            _pypi(
                license="BSD", classifiers=[BSD.removeprefix("Classifier: ").strip()]
            ),
            (["BSD License"], [], None),
        ),
    ],
    ids=["same", "installed-first", "placeholder", "not-installed", "classifier"],
)
def test_a_pypi_record_is_no_second_statement(
    installed: dict[str, str] | None,
    info: dict[str, Any],
    expected: tuple[list[str], list[str], str | None],
) -> None:
    graph = dependency_graph(installed, info)
    assert said(graph, package_id(graph, "dep")) == Said(*expected, [])


def test_two_statements_of_a_pypi_record_that_differ() -> None:
    info = _pypi(license="Apache-2.0", classifiers=[_trove(MIT)])
    graph = dependency_graph(None, info)
    package = package_id(graph, "dep")
    assert said(graph, package) == Said(
        ["Apache-2.0"], [], None, [["Apache-2.0", "MIT License"]]
    )
    (note,) = [
        json.loads(e["statement"])
        for e in graph
        if e["type"] == "Annotation" and '"candidates"' in e["statement"]
    ]
    assert [c["source"] for c in note["candidates"]] == [
        "Source: PyPI JSON API | Package: dep",
        "Source: PyPI JSON API | Package: dep | Field: info.classifiers",
    ]


def test_a_hostile_value_is_escaped_in_the_conflict() -> None:
    # it names a licence (GPL), and not which: it differs from the classifier
    info = _pypi(license="Apache-2.0 \u202e GPL", classifiers=[_trove(MIT)])
    (statement,) = [
        e["statement"]
        for e in dependency_graph(None, info)
        if e["type"] == "Annotation" and '"candidates"' in e["statement"]
    ]
    value = json.loads(statement)["candidates"][0]["value"]
    assert "GPL" in value and "\u202e" not in value and "u202e" in value


def test_a_whole_text_in_a_pypi_record_is_compared() -> None:
    """Too long to be the licence declared, it still says another one."""
    info = _pypi(license=APACHE_TEXT.decode(), classifiers=[_trove(MIT)])
    graph = dependency_graph(None, info)
    found = said(graph, package_id(graph, "dep"))
    assert (found.declared, found.concluded) == (["MIT"], [])
    assert len(found.conflicts) == 1


def test_a_long_notice_of_another_licence_is_compared() -> None:
    notice = "Licensed under the GNU GPL version 3 or a commercial licence. " * 4
    graph = dependency_graph(None, _pypi(license=notice, classifiers=[_trove(MIT)]))
    found = said(graph, package_id(graph, "dep"))
    assert (found.declared, found.concluded) == (["MIT"], [])
    assert len(found.conflicts) == 1


def test_each_of_two_dependencies_is_said(caplog: pytest.LogCaptureFixture) -> None:
    """Two that state the same words: a line of each, once each."""
    infos = {"license": "Expat license", "classifiers": [_trove(MIT)]}
    differ = _pypi(license="Apache-2.0", classifiers=[_trove(MIT)])
    with caplog.at_level(logging.INFO):
        for name in ("one", "two", "one"):
            for info in (infos, differ):
                record = _extract_pypi_license(info, name)
                read_dependency_licences(name, record)
    lines = [f"{r.levelname} {r.getMessage()}" for r in caplog.records]
    assert [line.split(":")[0] for line in lines] == [
        f"{level} PACKAGE={name}"
        for name in ("one", "two")
        for level in ("INFO", "WARNING")
    ]


def test_a_dependency_with_no_record_has_no_licence() -> None:
    graph = dependency_graph(None, None)
    assert said(graph, package_id(graph, "dep")) == Said([], [], None, [])
