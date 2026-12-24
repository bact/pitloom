# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Several ``License ::`` classifiers are one ``LicenseExpression``, the AND
of ``LicenseRef-loom-classifier-`` terms, whose ``customIdToUri`` maps
each term to the text element of its licence name; identical for the main
package and for a dependency's installed copy or PyPI record.

See also: :mod:`tests.assemble.test_license_elements_classifier` (the
cross-surface parity table) and :mod:`pitloom.extract.license_refs`.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3 import _fragments_refs
from pitloom.assemble.spdx3._fragments_refs import _find_dangling_references
from pitloom.assemble.spdx3._license_elements import TEXT_REF_PREFIX
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.project import ProjectFile, ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._core_metadata import license_from_classifiers
from pitloom.extract._license_resolve import DeclaredResolution
from pitloom.extract.license_refs import classifier_expression, classifier_terms
from tests._assembling import build
from tests._license_graph import (
    dependency_graph,
    graph_of,
    license_elements,
    license_targets,
    root_licences,
    two_packages,
)
from tests._spdx3_validate import assert_spdx3_valid

EXPR = "simplelicensing_LicenseExpression"
_MIT = "License :: OSI Approved :: MIT License"
_APACHE = "License :: OSI Approved :: Apache Software License"
#: "MIT License" is read as the id ``MIT``; "Apache Software License" names no
#: one id, so it stays a ``LicenseRef-`` term.
_AND = "LicenseRef-loom-classifier-Apache-Software-License AND MIT"


_SOURCES: dict[str, Callable[[list[str]], Any]] = {
    "dependency-installed": lambda found: dependency_graph(
        {}, classifiers=found, offline=True
    ),
    "dependency-pypi": lambda found: dependency_graph(None, {"classifiers": found}),
}
_PARENT = "License :: OSI Approved"


@pytest.mark.parametrize("source", list(_SOURCES))
@pytest.mark.parametrize(
    ("found", "expected", "warnings"),
    [
        ([_MIT, _APACHE], _AND, 1),
        ([_APACHE, _MIT, _APACHE], _AND, 1),
        ([_PARENT, _MIT], "MIT", 0),  # a trove parent is a category
        ([_PARENT], None, 0),  # alone too: as if no classifier
        ([_MIT, _MIT + " :: X"], "X", 0),  # a licence's own trove child
    ],
)
def test_a_dependencys_classifiers_are_the_same_and(
    source: str,
    found: list[str],
    expected: str | None,
    warnings: int,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = _SOURCES[source](found)
    targets = license_targets(graph, ("hasDeclaredLicense",))
    assert targets == ([] if expected is None else [expected])
    assert len(caplog.records) == warnings


def test_one_warning_per_set_of_classifiers(caplog: pytest.LogCaptureFixture) -> None:
    """The same set warns once per process; another set warns again."""
    other = "License :: OSI Approved :: BSD License"
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        for found in ([_MIT, _APACHE], [_APACHE, _MIT], [_MIT, other]):
            _SOURCES["dependency-installed"](found)
    assert len(caplog.records) == 2


def test_the_and_maps_each_term_to_its_names_text_element() -> None:
    graph = _SOURCES["dependency-installed"]([_MIT, _APACHE])
    by_id = {e["spdxId"]: e for e in graph if "spdxId" in e}
    (expression,) = [e for e in license_elements(graph) if e["type"] == EXPR]
    assert expression["simplelicensing_licenseExpression"] == _AND
    mapped = {
        entry["key"]: by_id[entry["value"]]["simplelicensing_licenseText"]
        for entry in expression["simplelicensing_customIdToUri"]
    }
    assert mapped == {r: n for r, n in classifier_terms(_AND) or [] if n}
    assert set(mapped.values()) == {"Apache Software License"}


_LONE = "Apache Software License"  # a trove name no SPDX id is read from


@pytest.mark.parametrize("order", [[_LONE, _AND], [_AND, _LONE]])
def test_a_name_text_is_shared_with_a_single_classifier_text(order: list[str]) -> None:
    """The member text element is the one a lone ``Apache Software License``
    elsewhere in the document records, whichever comes first: one element per
    text."""
    graph = two_packages(order)
    texts = {
        e["simplelicensing_licenseText"]: e["spdxId"]
        for e in graph
        if e["type"] == "simplelicensing_SimpleLicensingText"
    }
    assert len(texts) == len(
        [e for e in graph if e["type"] == "simplelicensing_SimpleLicensingText"]
    )
    assert sorted(texts) == ["Apache Software License"]
    (expression,) = [e for e in license_elements(graph) if e["type"] == EXPR]
    mapped = {e["value"] for e in expression["simplelicensing_customIdToUri"]}
    assert mapped == set(texts.values())


def test_an_and_of_classifiers_makes_no_wrapper_for_a_text_nothing_targets() -> None:
    """The AND maps its terms to the text elements directly: a wrapper
    (``LicenseRef-loom-text-``) is made only for a text a relationship
    targets."""
    graph = two_packages([_AND])
    assert [
        e
        for e in graph
        if str(e.get("simplelicensing_licenseExpression", "")).startswith(
            TEXT_REF_PREFIX
        )
    ] == []
    assert len([e for e in graph if e["type"] == EXPR]) == 1


def test_a_project_with_several_classifiers(tmp_path: Path) -> None:
    """End to end: the AND, a text element per name, simpleLicensing."""
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1.0"\n'
        f"classifiers = {json.dumps([_MIT, _APACHE])}\n",
        encoding="utf-8",
    )
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "__init__.py").write_text("", encoding="utf-8")
    graph: list[dict[str, Any]] = json.loads(
        generate_project_sbom(tmp_path, offline=True)
    )["@graph"]
    texts = [
        e["simplelicensing_licenseText"]
        for e in graph
        if e["type"] == "simplelicensing_SimpleLicensingText"
    ]
    assert sorted(texts) == ["Apache Software License"]
    assert license_targets(graph) == [_AND]
    document = next(e for e in graph if e["type"] == "SpdxDocument")
    assert "simpleLicensing" in document["profileConformance"]


@pytest.mark.parametrize(
    ("names", "ids", "terms"),
    [
        (["MIT License", "Apache Software License"], {}, 2),
        (["Other/Proprietary License", "a-b.c", "Licence é"], {}, 3),
        (["MIT License", "Apache Software License"], {"MIT License": "MIT"}, 2),
    ],
    ids=["refs", "encoded", "id-and-ref"],
)
def test_classifier_terms_round_trip(
    names: list[str], ids: dict[str, str], terms: int
) -> None:
    found = classifier_terms(classifier_expression(names, ids))
    assert found is not None and len(found) == terms
    assert [n for _, n in found] == [None if x in ids else x for x in names]
    assert all(
        re.fullmatch(r"LicenseRef-[A-Za-z0-9.\-]+", ref) for ref, n in found if n
    )


def test_a_reading_that_is_not_one_id_stays_a_reference() -> None:
    names = ["Apache Software License", "MIT License"]  # classifier order
    odd = DeclaredResolution(
        "MIT WITH Foo-exception", "listed_name", (), (), True, "licenseid==x", ()
    )
    with patch("pitloom.extract._core_metadata.resolve_value", return_value=odd):
        got = license_from_classifiers([_MIT, _APACHE])
    assert got == classifier_expression(names)
    assert "MIT WITH" not in (got or "")


def test_names_read_as_one_id_are_one_term() -> None:
    both = {"MIT License": "MIT", "The MIT License": "MIT"}
    assert classifier_expression(list(both), both) == "MIT"


@pytest.mark.parametrize(
    "expression",
    [
        "LicenseRef-loom-classifier-MIT-License",  # one term: not an AND
        "MIT AND ISC",  # no classifier term
        "LicenseRef-loom-classifier-MIT OR ISC AND MIT",  # a compound id term
        "LicenseRef-loom-classifier-a.2f AND LicenseRef-loom-classifier-b",
        "LicenseRef-loom-classifier-a.ZZ AND LicenseRef-loom-classifier-b",
        "LicenseRef-loom-classifier-.FF AND LicenseRef-loom-classifier-b",
        "LicenseRef-loom-classifier-a+ AND LicenseRef-loom-classifier-b",
        "LicenseRef-loom-classifier- AND LicenseRef-loom-classifier-b",
        "LicenseRef-x AND LicenseRef-y",  # a user's own references
        "LicenseRef-loom-classifier-- AND MIT",  # a name of one space
        "LicenseRef-loom-classifier-.09 AND MIT",  # a name of one tab
    ],
)
def test_other_expressions_are_not_classifier_terms(expression: str) -> None:
    assert classifier_terms(expression) is None


def _and_document(**extra: Any) -> Spdx3JsonExporter:
    """A project whose licence is the AND, with *extra* metadata."""
    project = ProjectMetadata(name="p", version="1.0", license_name=_AND, **extra)
    return build(DocumentModel(project=project, creation_metadata=CreationMetadata()))


def test_a_custom_id_target_in_the_document_must_resolve() -> None:
    """A ``customIdToUri`` value in the document's own namespace that names
    no element is dangling; an external licence URI is not."""
    exporter = _and_document()
    expression = next(
        o
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.simplelicensing_LicenseExpression)
    )
    assert not _find_dangling_references(exporter)
    namespace = str(expression.spdxId).split("#", 1)[0]
    missing = f"{namespace}#License-404"
    expression.simplelicensing_customIdToUri.append(
        spdx3.DictionaryEntry(key="LicenseRef-x", value=missing)
    )
    expression.simplelicensing_customIdToUri.append(
        spdx3.DictionaryEntry(key="LicenseRef-y", value="https://example.org/l")
    )
    assert _find_dangling_references(exporter) == [
        (str(expression.spdxId), "simplelicensing_customIdToUri", missing)
    ]


def test_the_document_is_looked_up_once_whatever_the_graph_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The namespace is read once, not per object: a per-object lookup scans
    the graph each time (quadratic; 20,000 files took 19 s)."""
    files = [
        ProjectFile(
            physical_path=f"p/f{index}.py",
            distribution_path=f"p/f{index}.py",
            digest_sha256=f"{index:064x}",
        )
        for index in range(50)
    ]
    exporter = _and_document(files=files)
    assert len(exporter.object_set.objects) > 50
    calls: list[object] = []
    # pylint: disable-next=protected-access
    real = _fragments_refs._find_main_document

    def counting(object_set: spdx3.SHACLObjectSet) -> object:
        calls.append(object_set)
        return real(object_set)

    monkeypatch.setattr(_fragments_refs, "_find_main_document", counting)
    assert not _find_dangling_references(exporter)
    # once for the declared external ids, once for the namespace
    assert len(calls) == 2


@pytest.mark.parametrize(
    ("concluded", "conflict"),
    [("MIT", False), ("ISC", True)],
    ids=["a-part", "no-part"],
)
def test_and_against_a_concluded_id(concluded: str, conflict: bool) -> None:
    """A licence the AND holds agrees with it; one it does not hold is a
    conflict (the listed-name match is for one name)."""
    graph = graph_of(_and_document(license_concluded=concluded))
    assert root_licences(graph)[:2] == ([_AND], [concluded])
    records = [e for e in graph if '"kind":"conflict"' in e.get("statement", "")]
    assert len(records) == int(conflict)


def test_a_document_with_the_and_validates(tmp_path: Path) -> None:
    sbom = tmp_path / "sbom.json"
    exporter = _and_document()
    sbom.write_text(exporter.to_json(), encoding="utf-8")
    assert_spdx3_valid(sbom)
