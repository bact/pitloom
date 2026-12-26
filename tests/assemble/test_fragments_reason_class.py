# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A missing, wrong or stray reason class in a fragment costs only itself:
the claim, outcome or record is kept and read, with one ``WARNING:``.

See also: ``tests/core/claim/test_reason_class_written.py`` (the printers
and readers), :mod:`pitloom.assemble.spdx3._fragments_reason_class`.
"""

from __future__ import annotations

import json
import logging
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._fragments_flip import (
    newer_fields_statement,
    one_comment_form,
)
from pitloom.assemble.spdx3._fragments_reason_class import warn_bad_reason_class
from pitloom.assemble.spdx3._fragments_stated import Stated, _claims, merge_made
from pitloom.assemble.spdx3._run_record_check import run_record_is_valid
from pitloom.assemble.spdx3.provenance import ENRICHMENT_SCHEMA_URL
from pitloom.core import claim as cm
from pitloom.core.claim.conflict import conflict_statement
from pitloom.core.evidence import readable_basis
from pitloom.logging_config import CODE_ATTR
from tests._merge_conflicts import (
    annotation,
    claim_line,
    claims_statement,
    document,
    element,
    merge,
)

pytestmark = [pytest.mark.platform, pytest.mark.handed_in_bad_data]

_SOURCE = cm.SourceRef(label="a.txt", kind="artifact-content")
_CLAIM = cm.Claim(
    field="name",
    source=_SOURCE,
    asserter="originator",
    basis="not-measured",
    reason="lfs-pointer",
)
_GOOD = cm.claim_string(_CLAIM)
_BAD = _GOOD.replace("Reason-Class: reference", "Reason-Class: fault")
_OUTCOME = (
    "Source: m.gguf | Kind: artifact-content | Outcome: refused | "
    "Reason: reader-not-run | Reason-Class: fault"
)


def test_a_fragment_s_bad_classes_keep_what_holds_them(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The record, the outcome and the comment line stay; one line names the
    rules broken."""
    assert _BAD != _GOOD
    record = dict(cm.claim_record(_CLAIM))
    del record["reason_class"]
    statement = json.loads(claims_statement(name=record))
    statement["source_outcome"] = [_OUTCOME]
    package = element(comment=claim_line("name", _BAD))
    caplog.set_level(logging.WARNING)
    fragment = [package, annotation(json.dumps(statement))]
    merged = merge(tmp_path, document("base"), [("f.json", fragment)])
    said = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert [getattr(r, CODE_ATTR, None) for r in said] == ["claim-invalid/reason-class"]
    assert "(reason-class-missing, reason-class-wrong)" in said[0].getMessage()
    assert "Reason-Class: fault" in merged.text
    (held,) = [json.loads(one) for one in merged.statements]
    assert held["field"]["name"] == record
    assert held["source_outcome"] == [_OUTCOME]


@pytest.mark.parametrize("bad", ["fault", None], ids=["wrong", "missing"])
def test_a_merge_record_with_a_bad_class_is_still_one(bad: str | None) -> None:
    """It is recognised, and written anew with the class of its reason."""
    one = cm.Claim(
        field="name",
        source=_SOURCE,
        asserter="originator",
        basis="declared",
        reason="near-miss",
        value="v",
    )
    record = cm.ConflictRecord(
        field="name",
        candidates=(
            cm.Candidate(claim=one, status="passed-over", fragment="a.json"),
            cm.Candidate(
                claim=replace(one, value="w"), status="passed-over", fragment="b.json"
            ),
        ),
    )
    statement: Any = conflict_statement(record)
    if bad is None:
        del statement["candidate"][0]["reason_class"]
    else:
        statement["candidate"][0]["reason_class"] = bad
    holder: Any = type("A", (), {"statement": json.dumps(statement)})()
    found = merge_made(holder)
    assert found is not None
    assert conflict_statement(found) == conflict_statement(record)


def test_a_claim_with_a_bad_class_is_read() -> None:
    stated = Stated("a.json", claim_line("name", _BAD), ())
    assert [claim.reason for claim in _claims(stated, "name")] == ["lfs-pointer"]
    assert readable_basis(cm.parse_claim_string(_BAD, field="name")) == "not-measured"


_NO_CLASS = _GOOD.replace(" | Reason-Class: reference", "")
_RECORD = {k: v for k, v in cm.claim_record(_CLAIM).items() if k != "reason_class"}


def _statement(schema: str, **more: Any) -> spdx3.Annotation:
    held = {"schema": schema, **more}
    return spdx3.Annotation(statement=json.dumps(held))


def _commented(comment: str) -> spdx3.software_Package:
    return spdx3.software_Package(comment=comment)


_CARRIERS: dict[str, spdx3.SHACLObject] = {
    "record": _statement(cm.FIELDS_SCHEMA_V2, kind="fields", field={"a": _RECORD}),
    "record-list": _statement(
        cm.FIELDS_SCHEMA_V2, kind="fields", field={"a": [_RECORD, _RECORD]}
    ),
    "statement-outcome": _statement(
        cm.FIELDS_SCHEMA_V2, kind="fields", source_outcome=[_OUTCOME]
    ),
    "conflict": _statement(
        cm.CONFLICT_SCHEMA,
        kind=cm.CONFLICT_KIND,
        field="name",
        candidate=[{**_RECORD, "status": "passed-over", "value": "v"}],
    ),
    "enrichment": _statement(
        ENRICHMENT_SCHEMA_URL, kind="enrichment", field={"a": _RECORD}
    ),
    "enrichment-list": _statement(
        ENRICHMENT_SCHEMA_URL, kind="enrichment", field={"a": [_RECORD, _RECORD]}
    ),
    "run-default": _statement(cm.RUN_SCHEMA, kind="run", default={"a": _RECORD}),
    "comment-claim": _commented(claim_line("name", f"{_NO_CLASS} | Note: a\\u003b b")),
    "comment-bare": _commented(_NO_CLASS),
    "comment-joined": _commented(f"text; {_NO_CLASS}\r\nmore"),
    "comment-outcome": _commented(f"Source outcome/1: {_OUTCOME}"),
}


@pytest.mark.parametrize("carrier", _CARRIERS)
def test_each_carrier_of_a_bad_class_is_said(
    carrier: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    warn_bad_reason_class([_CARRIERS[carrier]], "f.json", Path())
    codes = [getattr(r, CODE_ATTR, None) for r in caplog.records]
    assert codes == ["claim-invalid/reason-class"]


@pytest.mark.parametrize(
    "statement",
    [
        "not json",
        "[1]",
        json.dumps({"schema": "https://example.org/x", "field": {"a": _RECORD}}),
    ],
    ids=["not-json", "not-object", "other-schema"],
)
def test_an_annotation_of_no_claims_is_not_read(
    statement: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    warn_bad_reason_class([spdx3.Annotation(statement=statement)], "f.json", Path())
    assert not caplog.records


def test_each_fragment_with_a_bad_class_is_said(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    fragments = [(name, [element(comment=_NO_CLASS)]) for name in ("a.json", "b.json")]
    merge(tmp_path, document("base"), fragments)
    said = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    assert [line.partition(":")[0] for line in said] == ["FILE=a.json", "FILE=b.json"]


_WRONG_ENTRY = {
    "asserter": "sbom-tool",
    "basis": "declared",
    "kind": "artifact-content",
    "method": "derived",
    "source": "m",
    "technique": "tensor-element-sum",
    "reason": "near-miss",
    "reason_class": "fault",
}


def test_a_claim_with_a_bad_class_replaces_the_old_entry_of_its_statement() -> None:
    old = {
        "schema": cm.FIELDS_SCHEMA_V1,
        "kind": "fields",
        "fields": {"parameter_count": {"source": "m", "method": "tensor_element_sum"}},
    }
    new = json.dumps(
        {
            "schema": cm.FIELDS_SCHEMA_V2,
            "kind": "fields",
            "field": {"parameter_count": _WRONG_ENTRY},
        }
    )
    assert newer_fields_statement(json.dumps(old), new) == new


def test_a_claim_with_a_bad_class_replaces_the_old_entry_of_its_comment() -> None:
    claim = (
        "Source: m | Kind: artifact-content | Asserter: sbom-tool | "
        "Method: derived | Technique: tensor-element-sum | Basis: declared | "
        "Reason: near-miss | Reason-Class: fault"
    )
    new = claim_line("parameter_count", claim)
    old = "Metadata provenance: parameter_count: Source: m | Method: tensor_element_sum"
    assert one_comment_form(f"{old}\n{new}") == new


def test_a_run_default_with_a_bad_class_applies() -> None:
    default = {
        "asserter": "sbom-tool",
        "basis": "not-measured",
        "method": "derived",
        "technique": cm.TECHNIQUE_CONTENT_HASH,
        "reason": "lfs-pointer",
        "reason_class": "fault",
        "applies_to": ["file"],
    }
    statement = {
        "schema": cm.RUN_SCHEMA,
        "kind": cm.RUN_KIND,
        "setting": {},
        "default": {"verified_using": default},
        "scope": {},
    }
    assert run_record_is_valid(statement)
