# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.core.legacy_licence_entry: a licence claim printed as
today's entry, key by key and in today's order.

See also: ``test_legacy_entry.py`` (the printer of every other area) and
``tests/extract/test_license_entries.py`` (the claims of the writers).
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from pitloom.core import claim as cm
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import NO_FIELD
from pitloom.core.legacy_licence_entry import (
    RESOLUTION_METHOD,
    LicenceForm,
    legacy_change_notes,
    legacy_licence_entry,
    legacy_tool_text,
)
from pitloom.extract._license_change import NO_CHANGE, ValueChange

#: A claim's ``Tool`` (space form) and the one today's entry prints.
_TOOL = "licenseid 9.9"
_PRINTED_TOOL = "licenseid==9.9"
_FILE = cm.SourceRef(label="LICENSE", kind=cm.KIND_PACKAGE_FILE, container="a.tar.gz")
_KEY = cm.SourceRef(label="pyproject.toml", kind=cm.KIND_MANIFEST, location="k")
_STATED = cm.Claim(
    field=cm.LICENSE_FIELD, source=_KEY, asserter=cm.ORIGINATOR, basis=cm.DECLARED
)
_MATCHED = replace(
    _STATED,
    source=_FILE,
    method=cm.MATCHED,
    technique=cm.TECHNIQUE_LICENSE_TEXT,
    tool=_TOOL,
)
_RESPELLED = cm.ChangeSteps(written="Apache2", kinds=(cm.CHANGE_RESPELLED,), tool=_TOOL)
_DETECTION = "licenseid_detection"


@pytest.mark.parametrize(
    ("changed", "form", "expected"),
    [
        (NO_CHANGE, LicenceForm(), ""),
        # A change of form only holds no written value: the form's.
        (
            ValueChange(cm.ChangeSteps(kinds=(cm.CHANGE_FORM,))),
            LicenceForm(normalized_from="mit", tool="t 1"),
            " | Normalized-From: mit | Tool: t==1",
        ),
        (
            NO_CHANGE,
            LicenceForm(normalized_from="UNKNOWN"),
            " | Normalized-From: UNKNOWN",
        ),
        # The change's own written value and tool win over the form's.
        (
            ValueChange(_RESPELLED, None, ((1, "Apache2 -> Apache-2.0 (alias)"),)),
            LicenceForm(normalized_from="x", tool="y"),
            " | Normalized-From: Apache2 | Method: licenseid_resolution"
            f" | Resolution-1: Apache2 -> Apache-2.0 (alias) | Tool: {_PRINTED_TOOL}",
        ),
        (
            ValueChange(
                _RESPELLED,
                "GPL-2.0 (a or b)",
                ((1, "r1"), (2, "r2")),
                ((1, "e1"), (2, "e2")),
            ),
            LicenceForm(),
            " | Normalized-From: Apache2 | Method: licenseid_resolution"
            " | Resolution-1: r1 | Resolution-2: r2 | Expansion-1: e1"
            f" | Expansion-2: e2 | Tool: {_PRINTED_TOOL}"
            " | Deprecated-License-Id: GPL-2.0 (a or b)",
        ),
        (ValueChange(expansions=((1, "plus"),)), LicenceForm(), " | Expansion-1: plus"),
        # A number not used has no key.
        (ValueChange(expansions=((2, "p"),)), LicenceForm(), " | Expansion-2: p"),
        (
            ValueChange(superseded="GPL-2.0"),
            LicenceForm(),
            " | Deprecated-License-Id: GPL-2.0",
        ),
        # A value is untrusted text: a separator in it forges no key.
        (
            NO_CHANGE,
            LicenceForm(normalized_from="a | Tool: forged"),
            " | Normalized-From: a \\u007c Tool: forged",
        ),
    ],
    ids=[
        "none",
        "form-only",
        "placeholder",
        "respelled",
        "every-key",
        "expansion-alone",
        "unused-number",
        "deprecated-alone",
        "separator",
    ],
)
def test_change_notes(changed: ValueChange, form: LicenceForm, expected: str) -> None:
    assert legacy_change_notes(changed, form) == expected
    assert RESOLUTION_METHOD == "licenseid_resolution"


@pytest.mark.parametrize(
    ("claim", "form", "expected"),
    [
        # The claim's own label and location.
        (_STATED, LicenceForm(), "Source: pyproject.toml | Field: k"),
        (
            _STATED,
            LicenceForm(field="project.license"),
            "Source: pyproject.toml | Field: project.license",
        ),
        (
            _STATED,
            LicenceForm(field=NO_FIELD, rule="r"),
            "Source: pyproject.toml | Rule: r",
        ),
        # The form's label: no container, no location of the claim's.
        (
            replace(_STATED, source=_FILE),
            LicenceForm(source="LICENCE.md", field=NO_FIELD),
            "Source: LICENCE.md",
        ),
        (
            replace(_STATED, source=_FILE),
            LicenceForm(rule="stated-in-file"),
            "Source: LICENSE | File: a.tar.gz | Rule: stated-in-file",
        ),
        (
            _MATCHED,
            LicenceForm(method=_DETECTION, rule="single-text"),
            "Source: LICENSE | File: a.tar.gz | Method: licenseid_detection"
            f" | Rule: single-text | Tool: {_PRINTED_TOOL}",
        ),
        # A tool whose version was not read is in the claim, not written.
        (
            replace(_MATCHED, tool="licenseid"),
            LicenceForm(method=_DETECTION, rule="single-text", tool_written=False),
            "Source: LICENSE | File: a.tar.gz | Method: licenseid_detection"
            " | Rule: single-text",
        ),
        # A tool with no version that is written: as it is, no ``==``.
        (
            replace(_MATCHED, tool="licenseid"),
            LicenceForm(method=_DETECTION),
            "Source: LICENSE | File: a.tar.gz | Method: licenseid_detection"
            " | Tool: licenseid",
        ),
        # No tool of the claim's own to leave out: the change's is written.
        (
            replace(_STATED, change=_RESPELLED),
            LicenceForm(tool_written=False),
            "Source: pyproject.toml | Field: k | Normalized-From: Apache2"
            f" | Tool: {_PRINTED_TOOL}",
        ),
        # A dependency's file: Package, then the form's File.
        (
            replace(_MATCHED, package="dep"),
            LicenceForm(
                method=_DETECTION, source="installed metadata", file="d/LICENSE"
            ),
            "Source: installed metadata | Package: dep | File: d/LICENSE"
            f" | Method: licenseid_detection | Tool: {_PRINTED_TOOL}",
        ),
        # The change keys follow the claim's own.
        (
            replace(_STATED, change=_RESPELLED, superseded="GPL-2.0"),
            LicenceForm(),
            "Source: pyproject.toml | Field: k | Normalized-From: Apache2"
            f" | Tool: {_PRINTED_TOOL} | Deprecated-License-Id: GPL-2.0",
        ),
    ],
    ids=[
        "stated",
        "field-of-form",
        "no-field",
        "label-of-form",
        "container",
        "matched",
        "matched-no-version",
        "no-version-written",
        "tool-of-the-change",
        "dependency-file",
        "change",
    ],
)
def test_licence_entry(claim: cm.Claim, form: LicenceForm, expected: str) -> None:
    assert not cm.claim_problems(claim)
    assert legacy_licence_entry(claim, form) == expected
    assert "Value" not in expected


@pytest.mark.parametrize(
    ("claim", "form"),
    [
        # A match with no tool breaks a rule of the claim.
        (replace(_MATCHED, tool=None), LicenceForm(method=_DETECTION)),
        # A stated licence fits no row of the detection method.
        (_STATED, LicenceForm(method=_DETECTION)),
        (replace(_STATED, source=None), LicenceForm()),
    ],
    ids=["rule", "row", "no-source"],
)
def test_a_claim_the_printer_refuses(claim: cm.Claim, form: LicenceForm) -> None:
    with pytest.raises(InternalError):
        legacy_licence_entry(claim, form)


@pytest.mark.parametrize(
    ("tool", "printed"),
    [
        ("licenseid 0.10.1", "licenseid==0.10.1"),
        # Split at the first space only.
        ("a b c", "a==b c"),
        # A blank version read (``Version:``): ``licenseid==``, as today.
        ("licenseid ", "licenseid=="),
        # No version: as it is.
        ("licenseid", "licenseid"),
    ],
    ids=["versioned", "first-space", "blank-version", "no-version"],
)
def test_a_claims_tool_is_printed_in_todays_spelling(tool: str, printed: str) -> None:
    """A claim holds the space form; today's licence entry writes ``==``."""
    assert legacy_tool_text(tool) == printed
