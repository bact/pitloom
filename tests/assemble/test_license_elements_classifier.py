# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The main package's ``License ::`` classifier as a licence source on every
surface that reads core metadata, and a licence text kept as written.

See also: :mod:`tests.assemble.test_license_elements_surfaces`.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3.ai import add_ai_models
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.models import generate_spdx_id
from pitloom.core.project import ProjectMetadata
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from tests._code_records import coded
from tests._license_graph import (
    license_elements,
    license_targets,
    license_value,
    project_graph,
    root_licences,
    two_packages,
)
from tests.assemble._license_provenance import provenance_fields
from tests.assemble._license_readers import READERS
from tests.assemble.conftest import _DOC_NAME, _DOC_UUID, _make_ci

_BSD = "License :: OSI Approved :: BSD License"
_MIT = "License :: OSI Approved :: MIT License"
_CATEGORY = "License :: OSI Approved"
_PUBLIC_DOMAIN = "License :: Public Domain"
#: Several classifiers, in any order: each a licence of its own.
_BOTH = ("BSD License", "MIT")


@pytest.mark.parametrize("surface", list(READERS))
@pytest.mark.parametrize(
    ("license_name", "classifiers", "expected"),
    [
        pytest.param(None, [_BSD], "BSD License", id="classifier-only"),
        pytest.param("UNKNOWN", [_BSD], "BSD License", id="weak-license"),
        pytest.param("MIT", [_BSD], "MIT", id="license-wins"),
        pytest.param("NONE", [_BSD], "NONE", id="none-is-a-statement"),
        pytest.param("UNKNOWN", [], "NOASSERTION", id="weak-alone"),
        pytest.param(None, ["Topic :: Utilities"], None, id="no-license-class"),
        pytest.param(None, [_MIT, _BSD, _MIT], _BOTH, id="several"),
        # a field that names one of them: each is declared (free text)
        pytest.param("MIT", [_MIT, _BSD, _MIT], _BOTH, id="license-and-several"),
        # a trove parent is a category: the licence is its child alone
        pytest.param(None, ["License :: OSI Approved", _MIT], "MIT", id="trove-parent"),
        # a category alone is no classifier at all; another alone is kept
        pytest.param(None, [_CATEGORY], None, id="lone-category"),
        pytest.param("UNKNOWN", [_CATEGORY], "NOASSERTION", id="weak-and-category"),
        pytest.param(None, [_PUBLIC_DOMAIN], "Public Domain", id="lone-trove-name"),
        pytest.param("MIT", [_CATEGORY], "MIT", id="license-and-category"),
    ],
)
def test_main_package_classifier_is_the_same_on_every_surface(
    surface: str,
    license_name: str | None,
    classifiers: list[str],
    expected: str | tuple[str, ...] | None,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Directory (``pyproject.toml``, ``setup.cfg``, ``setup.py``) == build
    hook == sdist == wheel == installed: the same licence, declared (each is
    the package's own metadata) and concluded when it names one, and the
    classifier named in provenance when it was used. A placeholder licence is
    no reason to drop a classifier as redundant, so no WARNING."""
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        metadata = READERS[surface](license_name, classifiers, tmp_path)
    # Only a real SPDX string beside a classifier is the PEP 639 transitional
    # state, whose redundant classifiers are dropped with one WARNING.
    # A category alone states no licence: nothing redundant, no WARNING.
    transitional = (
        surface == "pyproject-string"
        and license_name in ("MIT", "NONE")
        and classifiers != [_CATEGORY]
    )
    assert not caplog.records
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        graph = project_graph(metadata)
    # A licence and a classifier that differ: one WARNING, none concluded.
    differ = license_name in ("MIT", "NONE") and classifiers == [_BSD]
    differ = differ and not transitional
    several = expected == _BOTH
    said = several and not transitional
    assert [code for code, _ in coded(caplog)] == (
        ["license-conflict"] * transitional
        + ["license-ambiguous"] * said
        + ["metadata-conflict"] * differ
    )
    declared, concluded, rule = root_licences(graph)
    if transitional and several:
        assert (declared, concluded) == (["MIT"], ["MIT"])
        return
    if several:
        assert sorted(declared) == [*_BOTH]
    else:
        assert declared == ([] if expected is None else [expected])
    # A sole statement naming a licence is concluded; several classifiers,
    # and a name or NOASSERTION, are not.
    named = expected in ("MIT", "NONE") and not differ
    assert concluded == ([expected] if named else [])
    assert rule == ("sole-statement" if named else None)
    assert license_targets(graph) == declared + concluded
    from_classifier = metadata.provenance.get("license", "").endswith(
        ("Field: Classifier", "classifiers", "setup(classifiers=...)")
    )
    # The classifier is used when no licence is stated (or a placeholder) and
    # something is recorded; its name is read as the SPDX id it names (MIT).
    assert from_classifier is (
        license_name in (None, "UNKNOWN") and expected not in (None, "NOASSERTION")
    )


@pytest.mark.parametrize(
    ("text", "kept"),
    [
        ("Custom Terms\n", "Custom Terms"),  # final line breaks dropped
        ("Custom Terms\r\n\r\n", "Custom Terms"),  # all of them
        ("Custom Terms\r", "Custom Terms"),
        ("a\n\nb\n\n", "a\n\nb"),  # inner ones kept
        ("  indented\n\ttext \n", "indented\n\ttext "),  # the rest verbatim
        ("\n\n\tText\n  more", "Text\n  more"),  # leading blank space dropped
    ],
)
def test_licence_text_is_kept_as_written_less_its_final_line_breaks(
    text: str, kept: str
) -> None:
    metadata = ProjectMetadata(name="p", version="1.0", license_name=text)
    (element,) = license_elements(project_graph(metadata))
    assert license_value(element) == kept


def test_texts_equal_when_stripped_share_the_first_seen_element() -> None:
    """The dedup key is the stripped text; the text kept is the first seen."""
    metadata = ProjectMetadata(
        name="p", version="1.0", license_name="Foo ", license_concluded="Foo"
    )
    (element,) = license_elements(project_graph(metadata))
    assert license_value(element) == "Foo "


@pytest.mark.parametrize(
    ("raw", "value"),
    [
        ("MIT OR Apache-2.0", "Apache-2.0 OR MIT"),  # operands reordered
        ("MIT OR MIT", "MIT"),  # a repeat collapsed
        ("MIT OR ISC OR MIT", "ISC OR MIT"),
        ("Apache-2.0+  OR  MIT", "Apache-2.0+ OR MIT"),
    ],
)
def test_a_rewritten_expression_records_its_change(raw: str, value: str) -> None:
    graph = two_packages([raw])
    (element,) = license_elements(graph)
    assert license_value(element) == value
    (package,) = [e["spdxId"] for e in graph if e["type"] == "software_Package"]
    (claim,) = map(json.loads, provenance_fields(graph, package))
    # A change of form alone, which has no ``written``.
    assert claim["change"] == ["form"] and "written" not in claim
    assert claim["value"] == value


def test_a_lone_surrogate_in_a_licence_still_serialises() -> None:
    metadata = ProjectMetadata(name="p", version="1.0", license_name="Foo\ud800")
    (element,) = license_elements(project_graph(metadata))
    assert license_value(element) == "Foo�"


@pytest.mark.parametrize(
    ("source", "relationship"),
    [
        ("Field: license", "hasConcludedLicense"),  # an entry with no source
        ("", "hasDeclaredLicense"),  # no entry: stated, its place not recorded
        ("Source: PyPI JSON API", "hasDeclaredLicense"),  # the originator's
        ("Source: model file", "hasDeclaredLicense"),  # the model's own statement
    ],
    ids=["no-source", "no-entry", "pypi", "own-file"],
)
def test_ai_model_licence_is_concluded_only_when_its_entry_has_no_source(
    source: str, relationship: str
) -> None:
    exporter = Spdx3JsonExporter()
    creation_info = _make_ci()
    main_pkg = spdx3.software_Package(
        spdxId=generate_spdx_id("Package", doc_name=_DOC_NAME, doc_uuid=_DOC_UUID),
        name="main",
        creationInfo=creation_info,
    )
    exporter.add_package(main_pkg)
    model = AiModelMetadata(name="m", license="MIT", provenance={"license": source})

    add_ai_models(
        [model],
        require_spdx_id(main_pkg),
        {},
        creation_info,
        _DOC_NAME,
        _DOC_UUID,
        exporter,
    )

    kinds = {
        str(obj.relationshipType).rsplit("/", 1)[-1]
        for obj in exporter.object_set.objects
        if isinstance(obj, spdx3.Relationship)
    }
    assert {"hasConcludedLicense", "hasDeclaredLicense"} & kinds == {relationship}
