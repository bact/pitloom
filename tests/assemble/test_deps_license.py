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

import json
from typing import Any
from unittest.mock import patch

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._license_elements import (
    LicenseElement,
    get_or_create_license_element,
    text_ref,
)
from pitloom.assemble.spdx3._license_relationship import build_license_relationship
from pitloom.assemble.spdx3.deps_license import build_license_elements
from pitloom.assemble.spdx3.provenance import (
    is_license_concluded,
    parse_provenance_value,
)
from pitloom.core import claim as cm
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.invocation import invocation_claim
from pitloom.core.models import _clear_doc_counters, compute_doc_uuid
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._license import clear_resolution_cache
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


def test_build_license_elements_empty_string_concluded_id_is_single_candidate() -> None:
    """An empty-string concluded_license_id (never a meaningful license id,
    unlike a field like requires_python where "" can mean "explicitly no
    constraint") must dispatch to single-candidate mode exactly like None
    -- not silently enter two-candidate mode with a spurious empty second
    candidate."""
    doc_uuid = compute_doc_uuid("empty-concluded", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter = Spdx3JsonExporter()
    ci = _make_ci()

    rel_declared, rel_concluded = build_license_elements(
        license_id="MIT",
        package_spdx_id="https://example.com/Package-1",
        license_provenance="Source: pyproject.toml | Field: project.license",
        creation_info=ci,
        doc_name="empty-concluded",
        doc_uuid=doc_uuid,
        exporter=exporter,
        concluded_license_id="",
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


def _two_candidates(
    declared: str, concluded: str
) -> tuple[
    tuple[spdx3.Relationship | None, spdx3.Relationship | None], Spdx3JsonExporter
]:
    """``build_license_elements()`` with both candidates, and its exporter."""
    doc_uuid = compute_doc_uuid("two", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter = Spdx3JsonExporter()
    rels = build_license_elements(
        license_id=declared,
        package_spdx_id="https://example.com/Package-1",
        license_provenance="Source: pyproject.toml | Field: project.license",
        creation_info=_make_ci(),
        doc_name="two",
        doc_uuid=doc_uuid,
        exporter=exporter,
        concluded_license_id=concluded,
    )
    return rels, exporter


@pytest.mark.parametrize(
    ("declared", "concluded", "expected"),
    [
        ("  ", "MIT", (False, True)),
        ("MIT", "  ", (True, False)),
        ("  ", "  ", (False, False)),
    ],
)
def test_build_license_elements_two_candidates_one_states_no_licence(
    declared: str, concluded: str, expected: tuple[bool, bool]
) -> None:
    """A candidate that states no licence yields no relationship and no
    conflict annotation; the other one is unaffected."""
    rels, exporter = _two_candidates(declared, concluded)

    assert tuple(r is not None for r in rels) == expected
    assert not [
        o for o in exporter.object_set.objects if isinstance(o, spdx3.Annotation)
    ]


@pytest.mark.parametrize(
    ("declared", "concluded", "same_target", "conflicts"),
    [
        ("UNKNOWN", "noassertion", True, 0),
        ("NONE", "none", True, 0),
        ("NOASSERTION", "MIT", False, 0),
        ("unknown", "MIT", False, 0),
        ("MIT", "UNKNOWN", False, 0),
        ("NONE", "MIT", False, 1),
        ("MIT", "none", False, 1),
        ("NOASSERTION", "NONE", False, 0),
        # a licence's SPDX List name and its id are one licence, either way: both
        # read as the id, so one element
        ("MIT License", "MIT", True, 0),
        ("MIT", "mit license", True, 0),
        # not the List name: another element, and the family of the id
        ("Apache Software License", "Apache-2.0", False, 0),
        ("Apache Software License", "MIT", False, 1),
    ],
)
def test_build_license_elements_two_candidates_with_individuals(
    declared: str, concluded: str, same_target: bool, conflicts: int
) -> None:
    """Two candidates that are the same individual (``UNKNOWN`` is
    ``NOASSERTION``) are no conflict. ``NOASSERTION`` against a real licence
    is none either, nor against ``NONE`` (it only says "unknown"; both
    relationships stay, each for its own role); ``NONE`` against a real
    licence is one."""
    (rel_declared, rel_concluded), exporter = _two_candidates(declared, concluded)

    assert rel_declared is not None and rel_concluded is not None
    assert (rel_declared.to == rel_concluded.to) is same_target
    objects = exporter.object_set.objects
    found = [
        o
        for o in objects
        if isinstance(o, spdx3.Annotation) and "candidates" in (o.statement or "")
    ]
    assert len(found) == conflicts
    # An individual never becomes an element.
    held = {
        getattr(o, "simplelicensing_licenseExpression", None)
        or getattr(o, "simplelicensing_licenseText", None)
        for o in objects
        if isinstance(o, spdx3.simplelicensing_AnyLicenseInfo)
    }
    assert not {"NOASSERTION", "NONE"} & {h for h in held if h}


@pytest.mark.parametrize(
    ("declared", "concluded"),
    [
        ("MIT License", "MIT"),
        ("MIT", "mit license"),
        # a deprecated id's List name, either way
        ("GNU Free Documentation License v1.3", "GFDL-1.3"),
        ("wxWindows", "wxWindows Library License"),
    ],
    ids=["name-id", "id-name", "deprecated-name-id", "deprecated-id-name"],
)
def test_a_list_name_is_its_id_only_through_the_reading(
    declared: str, concluded: str
) -> None:
    """LicenseID reads the SPDX List name as its id: one licence, no
    conflict. With no reading (no packaged list) the name stays text and no
    second list makes them one: the conflict is recorded."""
    (rel_declared, rel_concluded), exporter = _two_candidates(declared, concluded)
    assert rel_declared is not None and rel_concluded is not None
    assert rel_declared.to == rel_concluded.to
    assert not _conflicts(exporter)
    clear_resolution_cache()
    with patch(
        "pitloom.extract._license_resolve.resolve",
        side_effect=RuntimeError("no reading"),
    ):
        (rel_declared, rel_concluded), exporter = _two_candidates(declared, concluded)
    assert rel_declared is not None and rel_concluded is not None
    assert rel_declared.to != rel_concluded.to
    assert _conflicts(exporter)


def _conflicts(exporter: Spdx3JsonExporter) -> list[object]:
    return [
        o
        for o in exporter.object_set.objects
        if "conflict" in str(getattr(o, "statement", ""))
    ]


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


@pytest.mark.parametrize(
    "term",
    ["Foo-", ".09Foo", "Foo-.09", "-Foo-"],
    ids=["tail", "tab-head", "tab", "both"],
)
def test_a_classifier_name_with_edge_whitespace_still_builds(term: str) -> None:
    """A decoded name keeps its blank ends; the text is indexed stripped, so
    the lookup after making it must not use the raw name."""
    graph = two_packages([f"LicenseRef-loom-classifier-{term} AND MIT"])
    (text,) = _texts(graph)
    assert text.strip() == "Foo"
    (expression,) = [
        e
        for e in graph
        if e["type"] == "simplelicensing_LicenseExpression"
        and e["simplelicensing_customIdToUri"]
    ]
    (entry,) = expression["simplelicensing_customIdToUri"]
    mapped = {e["spdxId"]: e for e in graph if "spdxId" in e}[entry["value"]]
    assert mapped["simplelicensing_licenseText"] == text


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


def test_a_classifier_text_is_made_beside_a_user_text_ref_expression() -> None:
    graph = two_packages(
        [text_ref("Foo Terms"), "LicenseRef-loom-classifier-Foo-Terms AND MIT"]
    )
    assert _texts(graph) == ["Foo Terms"]


@pytest.mark.parametrize(
    "classifier_first", [True, False], ids=["and-first", "text-first"]
)
def test_a_classifier_name_and_a_text_with_a_blank_space_line_are_one_text(
    classifier_first: bool,
) -> None:
    """The text path empties a line of blank space; the classifier name gets
    the same rule, so the two are one text element in either order."""
    values = ["LicenseRef-loom-classifier-Foo.0A--.0ABar AND MIT", "Foo\n  \nBar"]
    graph = two_packages(values if classifier_first else values[::-1])
    assert _texts(graph) == ["Foo\n\nBar"]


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


def _claim_entry(asserter: cm.Asserter) -> ClaimEntry:
    """A provenance entry that keeps one claim of *asserter*."""
    source = cm.SourceRef(label="build.py", kind=cm.KIND_CALLER)
    claim = cm.Claim(
        field="license", source=source, asserter=asserter, basis=cm.DECLARED
    )
    return ClaimEntry.of((claim,))


#: A library caller's ``license_concluded`` argument, as its claim.
_CALLER = ClaimEntry.of((invocation_claim("license_concluded", "license_concluded"),))


_STATED = "Source: pyproject.toml | Field: project.license"
_DETECTED = "Source: LICENSE | Method: licenseid_detection"


@pytest.mark.parametrize(
    ("declared", "second", "roles"),
    [
        (_STATED, ("concluded", _DETECTED), ["declared", "detected"]),
        (_STATED, ("concluded", None), ["declared", "detected"]),
        (_STATED, ("other", _STATED), ["declared", "declared"]),
        (
            _STATED,
            ("concluded", _CALLER),
            ["declared", "sbomAuthorSupplied"],
        ),
        (
            _claim_entry(cm.OTHER_PARTY),
            ("other", _claim_entry(cm.SBOM_TOOL)),
            ["externalReported", "detected"],
        ),
    ],
    ids=["detected", "no-source", "two-declared", "caller", "claims"],
)
def test_a_licence_conflict_candidate_takes_its_own_claims_role(
    declared: str, second: tuple[str, str | None], roles: list[str]
) -> None:
    """Each candidate's role is that of the one claim its provenance keeps
    (a library caller's ``license_concluded`` is ``sbom-author``); a
    provenance not in the claim form gives its slot's role: ``declared``
    for a declared licence, ``detected`` for the concluded one."""
    slot, provenance = second
    keys: dict[str, Any] = (
        {"other_declared_id": "Apache-2.0", "other_declared_provenance": provenance}
        if slot == "other"
        else {
            "concluded_license_id": "Apache-2.0",
            "concluded_license_provenance": provenance,
        }
    )
    doc_uuid = compute_doc_uuid("roles", "1.0", [])
    _clear_doc_counters(doc_uuid)
    exporter = Spdx3JsonExporter()
    build_license_elements(
        license_id="MIT",
        package_spdx_id="https://example.com/Package-1",
        license_provenance=declared,
        creation_info=_make_ci(),
        doc_name="roles",
        doc_uuid=doc_uuid,
        exporter=exporter,
        **keys,
    )
    (found,) = _conflicts(exporter)
    statement = json.loads(str(getattr(found, "statement", "")))
    assert [c["role"] for c in statement["candidates"]] == roles
    assert [c["value"] for c in statement["candidates"]] == ["MIT", "Apache-2.0"]
