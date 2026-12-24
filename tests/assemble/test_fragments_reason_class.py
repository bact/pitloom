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

from pitloom.assemble.spdx3._fragments_stated import Stated, _claims, merge_made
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
    assert "source_outcome" in merged.text and "lfs-pointer" in merged.text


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
