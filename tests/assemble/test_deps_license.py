# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Unit tests for ``pitloom.assemble.spdx3.deps_license`` -- license-element
creation/truncation, declared-vs-concluded classification, the two-candidate
conflict rules (``NOASSERTION`` never conflicts, ``NONE`` does against a real
licence), and the defensive relationship-build raise.

See also: test_deps_enrichment_originator_license.py for the
higher-level, pipeline-integration license tests.
"""

# pylint: disable=protected-access
# pylint: disable=missing-function-docstring

from __future__ import annotations

from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._license_elements import (
    LicenseElement,
    get_or_create_license_element,
)
from pitloom.assemble.spdx3._license_relationship import build_license_relationship
from pitloom.assemble.spdx3.deps_license import build_license_elements
from pitloom.assemble.spdx3.provenance import (
    is_license_concluded,
    parse_provenance_value,
)
from pitloom.core.license_text_ref import text_ref
from pitloom.core.models import _clear_doc_counters, compute_doc_uuid
from pitloom.core.provenance import ProvenanceConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests._license_graph import two_packages

from .conftest import _make_ci


@pytest.mark.parametrize(
    ("value", "name"),
    [
        ("X" * 60, "X" * 60),
        ("X" * 61, "X" * 57 + "..."),
        ("X" * 80, "X" * 57 + "..."),
        # a whole custom licence text: only its first line names it
        (
            "Custom License\nAll rights reserved.\nSee LICENSE for details.",
            "Custom License",
        ),
    ],
    ids=["60", "61", "80", "multi-line"],
)
def test_get_or_create_license_element_names_it_short(value: str, name: str) -> None:
    doc_uuid = compute_doc_uuid("longlicense", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter = Spdx3JsonExporter()

    element = get_or_create_license_element(
        value, "Source: test", _make_ci(), "longlicense", doc_uuid, exporter
    )

    assert element is not None
    wrapper = exporter.object_set.obj_by_id[element.spdx_id]
    assert isinstance(wrapper, spdx3.simplelicensing_LicenseExpression)
    (entry,) = wrapper.simplelicensing_customIdToUri
    assert isinstance(entry, spdx3.DictionaryEntry) and entry.value is not None
    license_text = exporter.object_set.obj_by_id[entry.value]
    assert isinstance(license_text, spdx3.simplelicensing_SimpleLicensingText)
    assert license_text.name == name
    assert license_text.simplelicensing_licenseText == value


def test_a_licence_with_no_entry_has_an_element_with_no_provenance() -> None:
    doc_uuid = compute_doc_uuid("noentry", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter = Spdx3JsonExporter()
    element = get_or_create_license_element(
        "MIT",
        "",
        _make_ci(),
        "noentry",
        doc_uuid,
        exporter,
        provenance_config=ProvenanceConfig(format="both", detail="full"),
    )
    assert element is not None
    made = exporter.object_set.obj_by_id[element.spdx_id]
    assert isinstance(made, spdx3.simplelicensing_LicenseExpression)
    assert made.comment is None
    assert not list(exporter.object_set.foreach_type(spdx3.Annotation))


@pytest.mark.parametrize(
    ("provenance", "concluded"),
    [
        ("Source: pyproject.toml | Field: project.license", False),
        # How a value was read does not change whose statement it is.
        ("Source: pyproject.toml | Field: x | Method: licenseid_detection", False),
        ("Source: LICENSE | Method: licenseid_detection | Tool: licenseid==1", False),
        ("Source: CITATION.cff | Field: license", False),
        ("Source: codemeta.json | Field: license", False),
        ("Source: README.md | Method: yaml_frontmatter", False),
        ("Source: model.pt2 | Field: extra/license", False),
        (
            "Source: Hugging Face Hub | File: LICENSE | Method: licenseid_detection",
            False,
        ),
        ("Source: demo-1.0.dist-info | File: METADATA", False),
        ("Source: deployed package metadata | Package: dep", False),
        ("Source: installed metadata | Package: dep", False),
        ("Source: installed metadata | Package: dep | Field: Classifier", False),
        ("Source: PyPI JSON API | Package: dep", False),
        ("Source: PyPI JSON API (cached) | Package: dep", False),
        ("Field: license", True),  # no source: nobody's statement
    ],
)
def test_is_license_concluded_only_without_a_source(
    provenance: str, concluded: bool
) -> None:
    assert is_license_concluded(parse_provenance_value(provenance)) is concluded


def test_build_license_elements_single_candidate_transparent_source_is_declared() -> (
    None
):
    """build_license_elements() in single-candidate mode, given a
    transparent/method-less provenance, must return (rel_declared,
    None) -- not silently return None for both halves, which would leave
    the caller with no relationship to add at all for a value it does
    have."""
    doc_uuid = compute_doc_uuid("single-candidate", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()

    rel_declared, rel_concluded = build_license_elements(
        license_id="MIT",
        package_spdx_id="https://example.com/Package-1",
        license_provenance="Source: pyproject.toml | Field: project.license_concluded",
        creation_info=ci,
        doc_name="single-candidate",
        doc_uuid=doc_uuid,
        exporter=exporter,
    )

    assert rel_concluded is None
    assert rel_declared is not None
    assert rel_declared.relationshipType == spdx3.RelationshipType.hasDeclaredLicense


def test_build_license_relationship_raises_when_relationship_build_fails() -> None:
    """``build_relationship`` returns ``None`` when ``from_id`` is ``None``;
    ``build_license_relationship`` must fail loudly rather than silently
    swallow it."""
    ci = _make_ci()
    with pytest.raises(ValueError, match="Failed to build relationship"):
        build_license_relationship(
            None,  # type: ignore[arg-type]
            LicenseElement(
                "http://spdx.org/spdxdocs/license-1", "MIT", "", True, False
            ),
            spdx3.RelationshipType.hasDeclaredLicense,
            ci,
            "doc",
            "uuid",
            Spdx3JsonExporter(),
        )


@pytest.mark.parametrize("value", ["Acme custom terms", "MIT OR", "MIT"])
def test_a_licence_relationship_targets_an_any_license_info(value: str) -> None:
    """``hasDeclaredLicense``/``hasConcludedLicense`` accept only an
    ``AnyLicenseInfo``: a text is reached through a ``LicenseExpression``
    that maps its ``LicenseRef-`` to the text element."""
    graph = two_packages([value])
    by_id = {e["spdxId"]: e for e in graph if "spdxId" in e}
    targets = [
        by_id[t]
        for e in graph
        if e.get("relationshipType") in ("hasDeclaredLicense", "hasConcludedLicense")
        for t in e["to"]
    ]
    assert targets
    assert {t["type"] for t in targets} == {"simplelicensing_LicenseExpression"}
    if value == "MIT":
        return
    (entry,) = targets[0]["simplelicensing_customIdToUri"]
    assert entry["key"] == targets[0]["simplelicensing_licenseExpression"]
    assert by_id[entry["value"]]["type"] == "simplelicensing_SimpleLicensingText"
    assert by_id[entry["value"]]["simplelicensing_licenseText"] == value


def _texts(graph: list[dict[str, Any]]) -> list[str]:
    return sorted(
        e["simplelicensing_licenseText"]
        for e in graph
        if e["type"] == "simplelicensing_SimpleLicensingText"
    )


def test_a_user_expression_spelled_as_a_text_ref_does_not_take_the_text() -> None:
    """``LicenseRef-loom-text-<hash>`` as a licence of its own (the hash is
    computable) maps to no text: a later text of that hash still gets its
    own text element and a mapped wrapper."""
    ref = text_ref("Foo Terms")
    graph = two_packages([ref, "Foo Terms"])
    assert _texts(graph) == ["Foo Terms"]
    by_id = {e["spdxId"]: e for e in graph if "spdxId" in e}
    targets = [
        by_id[t]
        for e in graph
        if e.get("relationshipType") == "hasDeclaredLicense"
        for t in e["to"]
    ]
    assert [bool(t.get("simplelicensing_customIdToUri")) for t in targets] == [
        False,
        True,
    ]


def test_a_text_ref_expression_of_a_user_stays_its_own_element() -> None:
    """The user's expression and the text's wrapper share one string, not
    one element: the same declared value is the same element each time."""
    ref = text_ref("Foo Terms")
    graph = two_packages([ref, "Foo Terms", ref])
    targets = [
        e["to"][0] for e in graph if e.get("relationshipType") == "hasDeclaredLicense"
    ]
    assert len(targets) == 3
    assert targets[0] == targets[2] != targets[1]
