# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A control escaped where a provenance string is built (a file or key
name, ``sanitize_provenance_text``) is one the display pass cannot see:
the statement and the comment written from that string are noted in the
model's collector all the same, each only when it is written; and a
licence whose text the display escape changed is found by what it now
holds.

See also: tests/test_display_escape_merge_surfaces.py (each surface),
test_annotation_statement_display.py (a control the display pass escapes),
test_statement_escapes_drift.py (every writer hands the collector on).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import (
    COMMENT,
    LICENSE,
    STATEMENT,
    StatementEscapes,
    escaped_properties,
)
from pitloom.assemble.spdx3._provenance_encoders import (
    PitloomV1Encoder,
    provenance_escaped,
)
from pitloom.assemble.spdx3.ai import finish_display_text
from pitloom.assemble.spdx3.provenance import emit_provenance
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.provenance import (
    ProvenanceConfig,
    provenance_segment,
    provenance_source,
)
from pitloom.export.spdx3_json import Spdx3JsonExporter
from tests.warning_helpers import logged_warnings

from .conftest import _DOC_NAME, _DOC_UUID, _make_ci

_RLO = "\u202e"
_SUBJECT = "urn:example#Package-1"
#: As a reader builds them: the file name, then a key, each with U+202E.
_BY_FILE = provenance_source(f"ev{_RLO}il.gguf")
_BY_KEY = provenance_segment(provenance_source("m.gguf"), "Field", f"k{_RLO}")
_PLAIN = provenance_segment(provenance_source("m.gguf"), "Field", "k")


def test_the_builders_leave_no_control_for_the_display_pass() -> None:
    """Not vacuous: the strings below hold the escape, not the control."""
    assert _BY_FILE == "Source: ev\\u202eil.gguf"
    assert _BY_KEY == "Source: m.gguf | Field: k\\u202e"


@pytest.mark.parametrize(
    ("provenance", "expected"),
    [
        ({"name": _BY_FILE}, True),
        ({"name": _PLAIN, "license": _BY_KEY}, True),  # any one of them
        ({"name": _PLAIN}, False),
        ({}, False),
        # a field name is escaped by the display pass, which reports it
        ({f"k{_RLO}": _PLAIN}, False),
        # the six characters as the name's own text read the same
        ({"name": "Source: a\\u202eb.gguf"}, True),
        # no escape this module writes: upper-case hex, a letter, a cut one
        ({"name": "Source: a\\u202Eb | Note: \\u0041 \\u202"}, False),
    ],
    ids=["file", "key", "plain", "empty", "field-name", "literal", "not-ours"],
)
def test_provenance_escaped(provenance: dict[str, str], expected: bool) -> None:
    assert provenance_escaped(provenance) is expected


@pytest.mark.parametrize(
    ("provenance", "escaped"),
    [
        ({"name": _BY_FILE}, True),
        ({"name": _PLAIN}, False),
        ({f"k{_RLO}": _PLAIN}, True),  # the display pass, as before
    ],
    ids=["pre-escaped", "plain", "display-pass"],
)
def test_the_encoder_reports_an_escape_made_earlier(
    provenance: dict[str, str], escaped: bool
) -> None:
    shown = PitloomV1Encoder().encode_display(provenance)
    assert shown.escaped is escaped
    assert _RLO not in shown.text
    assert shown.text == PitloomV1Encoder().encode(provenance)


@pytest.mark.parametrize("source", [_BY_FILE, _PLAIN], ids=["escaped", "plain"])
@pytest.mark.parametrize(
    ("fmt", "written"),
    [
        ("annotation", {STATEMENT}),
        ("comment", {COMMENT}),
        ("both", {COMMENT, STATEMENT}),
    ],
)
def test_emit_provenance_notes_what_it_writes(
    fmt: str, written: set[str], source: str
) -> None:
    """Only the property written is noted, and only for a string that
    holds an escape."""
    package = spdx3.software_Package(spdxId=_SUBJECT, name="p", creationInfo=_make_ci())
    escapes = StatementEscapes()
    for collector in (escapes, None):  # ``None``: no model collects
        emit_provenance(
            package,
            {"name": source},
            _make_ci(),
            _DOC_NAME,
            _DOC_UUID,
            Spdx3JsonExporter(),
            provenance_config=ProvenanceConfig(format=fmt, detail="full"),
            escapes=collector,
        )
    expected = written if source == _BY_FILE else set()
    assert escapes.noted == {(_SUBJECT, prop) for prop in expected}
    assert escapes.subjects == ({_SUBJECT} if expected else set())


def test_a_noted_comment_is_named_after_its_element_s_label() -> None:
    own = spdx3.ai_AIPackage(spdxId="urn:x#own", name="m")
    licence = spdx3.simplelicensing_LicenseExpression(spdxId="urn:x#lic")
    escapes = StatementEscapes()
    for subject in ("urn:x#own", "urn:x#lic", "urn:x#elsewhere"):
        escapes.note(subject, COMMENT)
    escapes.note("urn:x#lic")
    named = escaped_properties([("", own), (LICENSE, licence)], escapes=escapes)
    assert named == ("comment", "license comment", "license statement")


# -- a licence escaped in place stays findable ----------------------------------


def _text(spdx_id: str, text: str) -> spdx3.simplelicensing_SimpleLicensingText:
    return spdx3.simplelicensing_SimpleLicensingText(
        spdxId=spdx_id, simplelicensing_licenseText=text
    )


def _finish(exporter: Spdx3JsonExporter, *elements: spdx3.Element) -> None:
    finish_display_text(
        AiModelMetadata(), [(LICENSE, e) for e in elements], exporter=exporter
    )


def test_an_escaped_licence_is_indexed_as_read_and_as_written(
    caplog: pytest.LogCaptureFixture,
) -> None:
    exporter = Spdx3JsonExporter()
    text = _text("urn:x#T", f"My{_RLO}Lic\n")
    expression = spdx3.simplelicensing_LicenseExpression(
        spdxId="urn:x#E", simplelicensing_licenseExpression=f"Lic{_RLO}"
    )
    plain = _text("urn:x#P", "Plain")
    for element in (text, expression, plain):
        exporter.add_license(element)
    _finish(exporter, text, expression, plain, spdx3.Organization(name="o"))
    assert text.simplelicensing_licenseText == "My\\u202eLic\n"
    found = exporter.find_license
    # as read: a later model of the build; as written: a fragment
    assert found("text-body", f"My{_RLO}Lic") == "urn:x#T"
    assert found("text-body", "My\\u202eLic") == "urn:x#T"
    assert found("expression", f"Lic{_RLO}") == "urn:x#E"
    assert found("expression", "Lic\\u202e") == "urn:x#E"
    assert found("text-body", "Plain") == "urn:x#P"
    assert [m.rsplit(" in ", 1)[1] for m in logged_warnings(caplog)] == [
        "license simplelicensing_licenseExpression, license simplelicensing_licenseText"
    ]


def test_the_escaped_key_of_another_licence_is_kept() -> None:
    """A text that held the six characters as its own was there first."""
    exporter = Spdx3JsonExporter()
    literal = _text("urn:x#L", "My\\u202eLic")
    raw = _text("urn:x#R", f"My{_RLO}Lic")
    exporter.add_license(literal)
    exporter.add_license(raw)
    _finish(exporter, literal, raw)
    assert exporter.find_license("text-body", "My\\u202eLic") == "urn:x#L"
    assert exporter.find_license("text-body", f"My{_RLO}Lic") == "urn:x#R"
