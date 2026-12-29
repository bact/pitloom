# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The credential scan reads the claim form: a claim record under
``fields`` of a ``fields/2`` statement, an entry of today's form under its
``legacy``, and the ``Metadata provenance/2:`` comment line, one value one
fingerprint in each.

See also: tests/export/test_spdx3_credentials_comment.py (today's line).
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from pitloom.assemble.spdx3 import _provenance_comment as comment_form
from pitloom.assemble.spdx3._provenance_encoders import PitloomV2Encoder
from pitloom.core import claim as cm
from pitloom.core.legacy_entry import claim_entry
from pitloom.export._spdx3_credentials import find_graph_credentials
from pitloom.export._spdx3_credentials._fields import (
    CLAIM_COMMENT_PREFIX,
    SOURCE_OUTCOME_COMMENT_PREFIX,
)
from pitloom.export._spdx3_credentials._mask import mask_graph_values
from tests.provenance_helpers import old_note, old_statement

_URL = "https://u:S3CRET@h.example/x"
_FIELD = "parameter_count"


def _claim_provenance() -> dict[str, str]:
    """A content-fact claim whose source label holds a credential."""
    found = cm.Claim(
        field=_FIELD,
        source=cm.SourceRef(label=_URL, kind=cm.KIND_ARTIFACT_CONTENT),
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=cm.TECHNIQUE_ELEMENT_COUNT,
        basis=cm.MEASURED,
    )
    return {_FIELD: claim_entry(found)}


def _annotation(provenance: dict[str, str]) -> dict[str, Any]:
    return {
        "spdxId": "urn:n",
        "contentType": PitloomV2Encoder.content_type,
        "statement": PitloomV2Encoder().encode(provenance),
    }


def _comment(provenance: dict[str, str]) -> dict[str, Any]:
    text = comment_form.build_provenance_comment(provenance)
    assert text is not None and text.startswith(CLAIM_COMMENT_PREFIX)
    return {"spdxId": "urn:c", "comment": text}


def test_the_claim_prefix_is_the_assemblers() -> None:
    """A drift guard: ``export`` cannot import ``assemble``."""
    assert CLAIM_COMMENT_PREFIX == comment_form.CLAIM_COMMENT_PREFIX
    assert SOURCE_OUTCOME_COMMENT_PREFIX == comment_form.SOURCE_OUTCOME_COMMENT_PREFIX


@pytest.mark.parametrize(
    ("element", "pointer"),
    [
        (_annotation, f"/statement/field/{_FIELD}/source"),
        (_comment, f"/comment/{_FIELD}/source"),
    ],
    ids=["record", "comment"],
)
def test_a_claim_is_read_in_either_form(element: Any, pointer: str) -> None:
    findings = find_graph_credentials([element(_claim_provenance())])
    assert len(findings) == 1
    found = findings[0]
    assert (found.pointer, found.value) == (pointer, _URL)


def test_both_forms_of_a_claim_state_one_fingerprint() -> None:
    provenance = _claim_provenance()
    record = find_graph_credentials([_annotation(provenance)])
    line = find_graph_credentials([_comment(provenance)])
    assert [f.fingerprint for f in record] == [f.fingerprint for f in line]


def test_an_older_entry_is_read_under_legacy_its_notes_a_list() -> None:
    dep = f"foo @ {_URL}"
    provenance = {"declared_constraint": " | ".join([old_note(dep)] * 2)}
    element = {
        "spdxId": "urn:n",
        "contentType": "application/json",
        "statement": old_statement(provenance),
    }
    found = find_graph_credentials([element])
    assert {f.pointer for f in found} == {
        "/statement/legacy/declared_constraint/note/0"
    }
    assert {f.value for f in found} == {dep}


def test_an_old_record_holding_its_notes_joined_is_split() -> None:
    """A ``note`` string (an earlier Pitloom joined the notes): split on
    ``" | "`` as that writer meant, each note read."""
    dep = f"foo @ {_URL}"
    statement = {
        "schema": cm.FIELDS_SCHEMA_V2,
        "kind": "fields",
        "legacy": {"declared_constraint": {"note": f"a | {dep} | b"}},
    }
    element = {
        "spdxId": "urn:a",
        "contentType": "application/json",
        "statement": json.dumps(statement),
    }
    found = find_graph_credentials([element])
    assert [(f.pointer, f.value) for f in found] == [
        ("/statement/legacy/declared_constraint/note", dep)
    ]


def test_an_agreeing_source_is_read_in_either_form() -> None:
    """A source that agrees with the claim's value is a label too: one
    finding in each form, one fingerprint; the list beside it is read
    item by item."""
    found = cm.Claim(
        field="license",
        source=cm.SourceRef(
            label="PKG-INFO",
            kind=cm.KIND_CORE_METADATA,
            location=("License", "Classifier"),
        ),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        agrees=(cm.Agreeing(source=_URL),),
    )
    assert not cm.claim_problems(found)
    provenance: dict[str, str] = {"license": claim_entry(found)}
    record = find_graph_credentials([_annotation(provenance)])
    line = find_graph_credentials([_comment(provenance)])
    assert [(f.pointer, f.value) for f in record] == [
        ("/statement/field/license/agrees/0/source", _URL)
    ]
    assert [(f.pointer, f.value) for f in line] == [("/comment/license/agrees", _URL)]
    assert [f.fingerprint for f in record] == [f.fingerprint for f in line]


def test_a_listed_name_is_read_in_either_form() -> None:
    """``Listed`` is a name a file system gave: read as any other value,
    in the record and on the comment line (a fragment's own, unchecked)."""
    found = cm.Claim(
        field=_FIELD,
        source=cm.SourceRef(label="m.gguf", kind=cm.KIND_ARTIFACT_CONTENT, listed=_URL),
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=cm.TECHNIQUE_ELEMENT_COUNT,
        basis=cm.MEASURED,
    )
    statement = {
        "schema": cm.FIELDS_SCHEMA_V2,
        "kind": "fields",
        "field": {_FIELD: cm.claim_record(found)},
    }
    record = {
        "spdxId": "urn:a",
        "contentType": "application/json",
        "statement": json.dumps(statement),
    }
    line = {
        "spdxId": "urn:c",
        "comment": f"{CLAIM_COMMENT_PREFIX}{_FIELD}: {cm.claim_string(found)}",
    }
    assert [(f.pointer, f.value) for f in find_graph_credentials([record])] == [
        (f"/statement/field/{_FIELD}/listed", _URL)
    ]
    assert [(f.pointer, f.value) for f in find_graph_credentials([line])] == [
        (f"/comment/{_FIELD}/listed", _URL)
    ]


_STEP = "{} -> Apache-2.0 (license_url)"


def _numbered_claim() -> cm.Claim:
    """A licence claim, a credential in the step of its second operand and
    in that of its tenth."""
    return cm.Claim(
        field="license",
        source=cm.SourceRef(label="setup.py", kind=cm.KIND_MANIFEST),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
        value="MIT",
        resolutions=((2, _STEP.format(_URL)), (10, "b")),
        expansions=((10, _STEP.format(_URL + "/y")),),
    )


def test_a_numbered_value_is_read_in_either_form() -> None:
    provenance: dict[str, str] = {"license": claim_entry(_numbered_claim())}
    record = find_graph_credentials([_annotation(provenance)])
    line = find_graph_credentials([_comment(provenance)])
    assert {(f.pointer, f.value) for f in record} == {
        ("/statement/field/license/resolution/2", _STEP.format(_URL)),
        ("/statement/field/license/expansion/10", _STEP.format(_URL + "/y")),
    }
    assert {(f.pointer, f.value) for f in line} == {
        ("/comment/license/resolution", _STEP.format(_URL)),
        ("/comment/license/expansion", _STEP.format(_URL + "/y")),
    }
    assert {f.fingerprint for f in record} == {f.fingerprint for f in line}


def test_a_numbered_value_of_a_conflict_record_is_masked_with_its_copy() -> None:
    """In the candidate, and in the element's own claim, which copies it."""
    claim = _numbered_claim()
    candidate = {**cm.claim_record(claim), "status": cm.COEXISTING}
    conflict = {
        "schema": cm.CONFLICT_SCHEMA,
        "kind": cm.CONFLICT_KIND,
        "field": "license",
        "candidate": [candidate, {"value": "ISC", "status": cm.COEXISTING}],
    }
    graph: list[dict[str, Any]] = [
        {"type": "Annotation", **_annotation({"license": claim_entry(claim)})},
        {
            "type": "Annotation",
            "spdxId": "urn:k",
            "contentType": "application/json",
            "statement": json.dumps(conflict),
        },
    ]
    mask_graph_values(graph)
    assert "S3CRET" not in json.dumps(graph)
    fields, record = (json.loads(one["statement"]) for one in graph)
    masked = _STEP.format("https://***:***@h.example/x")
    also = _STEP.format("https://***:***@h.example/x/y")
    for held in (fields["field"]["license"], record["candidate"][0]):
        assert held["resolution"] == {"2": masked, "10": "b"}
        assert held["expansion"] == {"10": also}
    # The numbers are no secret: they stay, and the record reads whole.
    read = cm.parse_claim_record(fields["field"]["license"], field="license")
    assert not read.problems
    assert read.claim.expansions == ((10, also),)
