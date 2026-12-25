# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``_find_dangling_references``
(:mod:`pitloom.assemble.spdx3._fragments_refs`) and
``_raise_on_dangling_references`` (:mod:`pitloom.assemble.spdx3.fragments`) --
the referential-integrity check
that catches a merged element (typically from a fragment) whose ``Relationship``/
``Annotation`` endpoint doesn't resolve to any object actually present in the
merged graph (and isn't a declared external reference either). The prototypical
cause is a fragment built against a base SBOM's old ``doc_uuid`` (see
:func:`pitloom.assemble._model_enrich.doc_identity_of`'s docstring)
merged against a regenerated base SBOM whose element ids have since shifted --
a dangling reference always fails the merge (:class:`FragmentMergeError`), it
is never just a warning.

See also: :mod:`tests.core.test_fragments_merge` for the general merge tests.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import _fragments_refs
from pitloom.assemble.spdx3._fragments_refs import NAMED_INDIVIDUAL_IDS
from pitloom.assemble.spdx3.fragments import (
    FragmentMergeError,
    _find_dangling_references,
    _raise_on_dangling_references,
    merge_fragments,
)
from pitloom.core.config import FragmentConfig
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.messages.fragments import warn_reference_not_found
from tests._license_graph import merged_fragment


def _creation_info() -> spdx3.CreationInfo:
    return spdx3.CreationInfo(
        specVersion="3.0.1", created=datetime(2026, 1, 1, tzinfo=timezone.utc)
    )


def test_find_dangling_references_relationship_to_missing_target() -> None:
    """A Relationship's ``to`` pointing at an id with no matching object
    in the graph is reported."""
    ci = _creation_info()
    pkg = spdx3.software_Package(
        spdxId="https://spdx.org/spdxdocs/x-1#Package-1", name="pkg", creationInfo=ci
    )
    rel = spdx3.Relationship(
        spdxId="https://spdx.org/spdxdocs/x-1#Relationship-1",
        from_="https://spdx.org/spdxdocs/x-1#Package-1",
        to=["https://spdx.org/spdxdocs/x-0#Package-1"],  # stale doc_uuid ("x-0")
        relationshipType=spdx3.RelationshipType.dependsOn,
        creationInfo=ci,
    )
    exporter = Spdx3JsonExporter()
    exporter.add_creation_info(ci)
    exporter.add_package(pkg)
    exporter.add_relationship(rel)

    dangling = _find_dangling_references(exporter)

    assert dangling == [
        (
            "https://spdx.org/spdxdocs/x-1#Relationship-1",
            "to",
            "https://spdx.org/spdxdocs/x-0#Package-1",
        )
    ]


def test_find_dangling_references_relationship_from_missing_source() -> None:
    """A Relationship's ``from`` pointing at a missing id is also
    reported, independently of ``to``."""
    ci = _creation_info()
    pkg = spdx3.software_Package(
        spdxId="https://spdx.org/spdxdocs/x-1#Package-1", name="pkg", creationInfo=ci
    )
    rel = spdx3.Relationship(
        spdxId="https://spdx.org/spdxdocs/x-1#Relationship-1",
        from_="https://spdx.org/spdxdocs/x-0#Package-1",  # stale doc_uuid ("x-0")
        to=["https://spdx.org/spdxdocs/x-1#Package-1"],
        relationshipType=spdx3.RelationshipType.dependsOn,
        creationInfo=ci,
    )
    exporter = Spdx3JsonExporter()
    exporter.add_creation_info(ci)
    exporter.add_package(pkg)
    exporter.add_relationship(rel)

    dangling = _find_dangling_references(exporter)

    assert dangling == [
        (
            "https://spdx.org/spdxdocs/x-1#Relationship-1",
            "from",
            "https://spdx.org/spdxdocs/x-0#Package-1",
        )
    ]


def test_find_dangling_references_annotation_missing_subject() -> None:
    """An Annotation's ``subject`` pointing at a missing id is reported."""
    ci = _creation_info()
    ann = spdx3.Annotation(
        spdxId="https://spdx.org/spdxdocs/x-1#Annotation-1",
        subject="https://spdx.org/spdxdocs/x-0#Package-1",
        annotationType=spdx3.AnnotationType.other,
        statement="stale",
        creationInfo=ci,
    )
    exporter = Spdx3JsonExporter()
    exporter.add_creation_info(ci)
    exporter.add_annotation(ann)

    dangling = _find_dangling_references(exporter)

    assert dangling == [
        (
            "https://spdx.org/spdxdocs/x-1#Annotation-1",
            "subject",
            "https://spdx.org/spdxdocs/x-0#Package-1",
        )
    ]


def test_find_dangling_references_root_of_a_collection() -> None:
    sbom = spdx3.software_Sbom()
    sbom.spdxId = "https://example.org/sbom"
    sbom.rootElement = ["https://example.org/gone", sbom]
    exporter = Spdx3JsonExporter()
    exporter.object_set.add(sbom)
    found = _find_dangling_references(exporter)
    assert found == [(sbom.spdxId, "rootElement", "https://example.org/gone")]


def test_find_dangling_references_all_resolved_is_empty() -> None:
    """No false positives: every endpoint resolving to a real object in
    the graph reports nothing."""
    ci = _creation_info()
    pkg1 = spdx3.software_Package(
        spdxId="https://spdx.org/spdxdocs/x-1#Package-1", name="a", creationInfo=ci
    )
    pkg2 = spdx3.software_Package(
        spdxId="https://spdx.org/spdxdocs/x-1#Package-2", name="b", creationInfo=ci
    )
    rel = spdx3.Relationship(
        spdxId="https://spdx.org/spdxdocs/x-1#Relationship-1",
        from_="https://spdx.org/spdxdocs/x-1#Package-1",
        to=["https://spdx.org/spdxdocs/x-1#Package-2"],
        relationshipType=spdx3.RelationshipType.dependsOn,
        creationInfo=ci,
    )
    exporter = Spdx3JsonExporter()
    exporter.add_creation_info(ci)
    exporter.add_package(pkg1)
    exporter.add_package(pkg2)
    exporter.add_relationship(rel)

    result = _find_dangling_references(exporter)
    assert isinstance(result, list)
    assert not result


def test_raise_on_dangling_references_logs_and_raises(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """End-to-end: each dangling reference gets its own ``WARNING:``
    (naming both the referencing element and the missing target, so a
    stale-fragment merge is diagnosable, not a silent no-op), and the
    merge must still fail -- a dangling reference is never just a
    warning."""
    ci = _creation_info()
    pkg = spdx3.software_Package(
        spdxId="https://spdx.org/spdxdocs/x-1#Package-1", name="pkg", creationInfo=ci
    )
    rel = spdx3.Relationship(
        spdxId="https://spdx.org/spdxdocs/x-1#Relationship-1",
        from_="https://spdx.org/spdxdocs/x-1#Package-1",
        to=["https://spdx.org/spdxdocs/x-0#Package-1"],
        relationshipType=spdx3.RelationshipType.dependsOn,
        creationInfo=ci,
    )
    exporter = Spdx3JsonExporter()
    exporter.add_creation_info(ci)
    exporter.add_package(pkg)
    exporter.add_relationship(rel)

    with caplog.at_level(logging.WARNING):
        with pytest.raises(
            FragmentMergeError,
            match="1 reference\\(s\\) to elements not in the merged document",
        ) as raised:
            _raise_on_dangling_references(exporter)

    assert raised.value.pitloom_code == "reference-not-found"
    assert [r.getMessage() for r in caplog.records] == [
        "Merge: ELEMENT=https://spdx.org/spdxdocs/x-1#Relationship-1: to names "
        "https://spdx.org/spdxdocs/x-0#Package-1, which is not in the merged "
        "document; take the fragment out, regenerate the base SBOM, then "
        "run the enrichment again"
    ]


@pytest.mark.parametrize("reverse", [False, True], ids=["fwd", "rev"])
def test_dangling_references_are_said_sorted_whatever_the_order_added(
    reverse: bool, caplog: pytest.LogCaptureFixture
) -> None:
    """Six dangling relationships print in id order, the same lines in any
    order the objects were added (the graph is a set)."""
    ci = _creation_info()
    exporter = Spdx3JsonExporter()
    exporter.add_creation_info(ci)
    ids = [f"https://spdx.org/spdxdocs/x-1#Relationship-{n}" for n in range(6)]
    for spdx_id in reversed(ids) if reverse else ids:
        exporter.add_relationship(
            spdx3.Relationship(
                spdxId=spdx_id,
                from_="https://spdx.org/spdxdocs/x-1#Package-1",
                to=["https://spdx.org/spdxdocs/x-0#Package-1"],
                relationshipType=spdx3.RelationshipType.dependsOn,
                creationInfo=ci,
            )
        )
    with caplog.at_level(logging.WARNING):
        with pytest.raises(FragmentMergeError, match="12 reference"):
            _raise_on_dangling_references(exporter)
    said = [r.getMessage().split(": ")[1] for r in caplog.records]
    assert said == sorted(said)
    assert {m.removeprefix("ELEMENT=") for m in said} == set(ids)


def test_find_dangling_references_sorts_what_the_objects_yield(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The list is sorted by the function, not by the (set) order the
    objects come in: an unsorted source gives a sorted result."""
    ci = _creation_info()
    exporter = Spdx3JsonExporter()
    exporter.add_creation_info(ci)
    exporter.add_relationship(
        spdx3.Relationship(
            spdxId="https://spdx.org/spdxdocs/x-1#Relationship-1",
            from_="https://spdx.org/spdxdocs/x-1#Package-1",
            to=["https://spdx.org/spdxdocs/x-0#Package-1"],
            relationshipType=spdx3.RelationshipType.dependsOn,
            creationInfo=ci,
        )
    )
    unsorted = [(f"id-{n}", "to", "t") for n in (3, 1, 2, 0)]
    calls: list[int] = []

    def _yield_once(*_args: object) -> list[tuple[str, str, str]]:
        calls.append(1)
        return list(unsorted) if len(calls) == 1 else []

    monkeypatch.setattr(_fragments_refs, "_dangling_refs_for_object", _yield_once)
    monkeypatch.setattr(_fragments_refs, "_dangling_custom_ids", lambda *_a: [])
    found = _find_dangling_references(exporter)
    assert found != unsorted  # the input was unsorted
    assert found == sorted(unsorted)


def test_empty_reference_is_said_as_a_dash(caplog: pytest.LogCaptureFixture) -> None:
    """A fragment's empty IRI has no spelling to show: one coded line with
    ``-``, not a crash."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        warn_reference_not_found(
            logging.getLogger("pitloom"),
            spdx_id="https://spdx.org/spdxdocs/x-1#Relationship-1",
            prop="to",
            reference="",
        )
    (record,) = caplog.records
    assert " to names -, which is not in the merged document" in record.getMessage()
    assert getattr(record, "pitloom_code", None) == "reference-not-found"


def test_find_dangling_references_excludes_declared_external_imports() -> None:
    """A Relationship endpoint matching a declared ``ExternalMap`` in the
    main document's ``import_`` is a legitimate external reference, not a
    dangling one -- must not be reported."""
    ci = _creation_info()
    main_doc = spdx3.SpdxDocument(
        spdxId="https://spdx.org/spdxdocs/x-1",
        creationInfo=ci,
        import_=[
            spdx3.ExternalMap(
                externalSpdxId="https://spdx.org/spdxdocs/other-doc#Package-9",
                locationHint="other-fragment.spdx3.json",
            )
        ],
    )
    pkg = spdx3.software_Package(
        spdxId="https://spdx.org/spdxdocs/x-1#Package-1", name="pkg", creationInfo=ci
    )
    rel = spdx3.Relationship(
        spdxId="https://spdx.org/spdxdocs/x-1#Relationship-1",
        from_="https://spdx.org/spdxdocs/x-1#Package-1",
        to=["https://spdx.org/spdxdocs/other-doc#Package-9"],
        relationshipType=spdx3.RelationshipType.dependsOn,
        creationInfo=ci,
    )
    exporter = Spdx3JsonExporter()
    exporter.add_creation_info(ci)
    exporter.add_document(main_doc)
    exporter.add_package(pkg)
    exporter.add_relationship(rel)

    result = _find_dangling_references(exporter)
    assert isinstance(result, list)
    assert not result


_TERMS = "https://spdx.org/rdf/3.0.1/terms"
#: Named individuals of SPDX 3 ``Element`` classes (compact JSON name, IRI).
_INDIVIDUALS = [
    ("NoAssertionElement", f"{_TERMS}/Core/NoAssertionElement"),
    ("NoneElement", f"{_TERMS}/Core/NoneElement"),
    ("SpdxOrganization", f"{_TERMS}/Core/SpdxOrganization"),
    (
        "expandedlicensing_NoAssertionLicense",
        f"{_TERMS}/ExpandedLicensing/NoAssertionLicense",
    ),
    (
        "expandedlicensing_NoneLicense",
        f"{_TERMS}/ExpandedLicensing/NoneLicense",
    ),
]
#: Look-alikes that are not element individuals: still dangling.
_NOT_INDIVIDUALS = [
    f"{_TERMS}/Core/NoSuchIndividual",
    f"{_TERMS}/Core/HashAlgorithm/sha256",
    "NoAssertionElement",
]


def _one_package_exporter(
    *, from_: str | None = None, to: str | None = None
) -> Spdx3JsonExporter:
    """An exporter whose only relationship has the given endpoints (the
    package's id where one is ``None``)."""
    ci = _creation_info()
    pkg_id = "https://spdx.org/spdxdocs/x-1#Package-1"
    exporter = Spdx3JsonExporter()
    exporter.add_creation_info(ci)
    exporter.add_package(
        spdx3.software_Package(spdxId=pkg_id, name="pkg", creationInfo=ci)
    )
    exporter.add_relationship(
        spdx3.Relationship(
            spdxId="https://spdx.org/spdxdocs/x-1#Relationship-1",
            from_=from_ or pkg_id,
            to=[to or pkg_id],
            relationshipType=spdx3.RelationshipType.hasDeclaredLicense,
            creationInfo=ci,
        )
    )
    return exporter


def test_named_individual_ids_are_read_from_the_bindings() -> None:
    """Every element individual is covered, and no enumeration value."""
    assert {iri for _, iri in _INDIVIDUALS} == NAMED_INDIVIDUAL_IDS
    assert spdx3.HashAlgorithm.sha256 not in NAMED_INDIVIDUAL_IDS


@pytest.mark.parametrize("iri", [iri for _, iri in _INDIVIDUALS])
def test_named_individual_relationship_source_is_not_dangling(iri: str) -> None:
    """The ``to`` end is covered by the merge test below."""
    assert not _find_dangling_references(_one_package_exporter(from_=iri))


def test_named_individual_annotation_subject_is_not_dangling() -> None:
    ci = _creation_info()
    exporter = Spdx3JsonExporter()
    exporter.add_creation_info(ci)
    exporter.add_annotation(
        spdx3.Annotation(
            spdxId="https://spdx.org/spdxdocs/x-1#Annotation-1",
            subject=spdx3.IndividualElement.NoneElement,
            annotationType=spdx3.AnnotationType.other,
            statement="s",
            creationInfo=ci,
        )
    )
    assert not _find_dangling_references(exporter)


@pytest.mark.parametrize("target", _NOT_INDIVIDUALS)
def test_non_individual_lookalike_is_still_dangling(target: str) -> None:
    dangling = _find_dangling_references(_one_package_exporter(to=target))
    assert [d[2] for d in dangling] == [target]


@pytest.mark.parametrize("form", ["compact", "iri"])
@pytest.mark.parametrize(("compact", "iri"), _INDIVIDUALS)
def test_merging_a_fragment_that_references_an_individual_succeeds(
    tmp_path: Path, form: str, compact: str, iri: str
) -> None:
    """Both JSON spellings of an individual merge, and the relationship to
    it is kept (not dropped, which would pass vacuously). ``dependsOn``: a
    licence relationship takes only a licence individual."""
    exporter = merged_fragment(
        tmp_path, compact if form == "compact" else iri, "dependsOn"
    )
    ends = [
        t
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Relationship)
        for t in o.to
    ]
    assert ends == [iri]


def test_merging_a_fragment_with_a_truly_dangling_target_still_raises(
    tmp_path: Path,
) -> None:
    with pytest.raises(
        FragmentMergeError,
        match="1 reference\\(s\\) to elements not in the merged document",
    ):
        merged_fragment(tmp_path, f"{_TERMS}/Core/NoSuchIndividual")


@pytest.mark.platform  # a path no file is at
def test_a_merge_that_loads_no_fragment_does_not_check_the_base_graph(
    tmp_path: Path,
) -> None:
    """With nothing new merged there is nothing new to dangle: a reference
    the base already left open is not this merge's to raise."""
    exporter = _one_package_exporter(to="https://spdx.org/spdxdocs/x-1#gone")
    assert _find_dangling_references(exporter)  # the base is broken
    configured = [FragmentConfig(path="missing.json")]
    assert merge_fragments(tmp_path, configured, exporter) == 0


def _licence_graph(target: str) -> Spdx3JsonExporter:
    """A document whose ``LicenseExpression`` maps ``LicenseRef-x`` to
    *target*, beside a second one it may point at."""
    ns = "https://spdx.org/spdxdocs/x-1"
    ci = _creation_info()
    exporter = Spdx3JsonExporter()
    exporter.add_creation_info(ci)
    exporter.add_document(spdx3.SpdxDocument(spdxId=ns, creationInfo=ci))
    exporter.object_set.add(
        spdx3.simplelicensing_LicenseExpression(
            spdxId=f"{ns}#known",
            creationInfo=ci,
            simplelicensing_licenseExpression="LicenseRef-known",
        )
    )
    exporter.object_set.add(
        spdx3.simplelicensing_LicenseExpression(
            spdxId=f"{ns}#L",
            creationInfo=ci,
            simplelicensing_licenseExpression="LicenseRef-x",
            simplelicensing_customIdToUri=[
                spdx3.DictionaryEntry(key="LicenseRef-x", value=target)
            ],
        )
    )
    return exporter


@pytest.mark.parametrize(
    ("target", "dangling"),
    [
        ("https://spdx.org/spdxdocs/x-1#known", False),
        ("https://spdx.org/spdxdocs/x-1#gone", True),
        ("https://example.org/licenses/x", False),
        ("https://spdx.org/spdxdocs/x-1other#L", False),
    ],
    ids=["own-known", "own-missing", "external", "prefix-lookalike"],
)
def test_a_custom_id_dangles_only_in_the_documents_own_namespace(
    target: str, dangling: bool
) -> None:
    """A value elsewhere is an external licence URI, not checked; a prefix
    the namespace merely starts with (no ``#``) is elsewhere too."""
    found = _find_dangling_references(_licence_graph(target))
    expected = [
        (
            "https://spdx.org/spdxdocs/x-1#L",
            "simplelicensing_customIdToUri",
            target,
        )
    ]
    assert found == (expected if dangling else [])
