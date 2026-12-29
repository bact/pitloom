# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A claim of the provenance comment or of a ``fields`` statement in the
fragment merge: the comment's prefix, the drop of an entry by its basis, and
the drop of a superseded ``not-measured`` claim.

See also: tests/assemble/test_fragments_evidence.py (the merge's surfaces),
:mod:`pitloom.assemble.spdx3._provenance_comment`.
"""

# pylint: disable=missing-function-docstring,protected-access

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3 import _fragments_evidence as evidence_drop
from pitloom.assemble.spdx3._fragments_model_names import drop_comment_provenance
from pitloom.assemble.spdx3._provenance_comment import (
    CLAIM_COMMENT_PREFIX,
    claim_comment_line,
    claim_comment_parts,
)
from pitloom.core.claim import (
    FIELDS_KIND,
    FIELDS_SCHEMA_V2,
    NOT_MEASURED,
    Basis,
    Claim,
    SourceRef,
    claim_record,
    claim_string,
)
from pitloom.export._spdx3_credentials import find_graph_credentials
from tests.assemble.test_fragments_evidence import _HASH, _NS, _dataset, _info, _merge

_ABSENT_CLAIM = Claim(
    field="verified_using",
    source=SourceRef(label="d", kind="artifact-content"),
    asserter="sbom-tool",
    method="derived",
    technique="content-hash",
    basis="not-measured",
    reason="over-dataset-hash-size",
)
_NAME_CLAIM = Claim(
    field="name",
    source=SourceRef(label="d", kind="artifact-name"),
    asserter="sbom-tool",
    method="synthesized",
    technique="file-name-stem",
    basis="inferred",
)
_ABSENT = claim_string(_ABSENT_CLAIM)
_NAME = claim_string(_NAME_CLAIM)


def _claim_line(**entries: str) -> str:
    return CLAIM_COMMENT_PREFIX + "; ".join(f"{k}: {v}" for k, v in entries.items())


@pytest.mark.parametrize(
    ("line", "parts"),
    [
        (f"{CLAIM_COMMENT_PREFIX}a: b; c: d", ["a: b", "c: d"]),
        ("Metadata provenance: a: b", None),  # an earlier release's
        ("Metadata provenance/2:a: b", None),
        ("Metadata provenance/3: a: b", None),
        ("Metadata provenance", None),
        (f" {CLAIM_COMMENT_PREFIX}a: b", None),
    ],
    ids=["claim", "old", "no-space", "v3", "stem", "indent"],
)
def test_a_line_is_read_by_its_prefix_only(line: str, parts: list[str] | None) -> None:
    assert claim_comment_parts(line) == parts
    if parts is not None:
        assert claim_comment_line(parts) == line


@pytest.mark.parametrize(
    ("entry", "basis", "drops"),
    [
        (_ABSENT, NOT_MEASURED, True),
        (_NAME, NOT_MEASURED, False),
        (claim_string(Claim(field="f", basis="declared")), "declared", True),
        (_ABSENT + " | Zzz: x", NOT_MEASURED, False),
        ("Source: not-measured.bin", NOT_MEASURED, False),
        ("Zzz: x", None, True),
    ],
    ids=["same", "other", "declared", "unreadable", "none", "any-basis"],
)
def test_an_entry_goes_only_with_its_basis(
    entry: str, basis: Basis | None, drops: bool
) -> None:
    comment = "\n".join(["note", _claim_line(size=entry, name=_NAME)])
    kept = drop_comment_provenance(comment, "size", basis=basis)
    left = "\n".join(["note", _claim_line(name=_NAME)])
    assert kept == (left if drops else comment)


@pytest.mark.parametrize("basis", [NOT_MEASURED, None], ids=["basis", "any"])
def test_a_line_left_empty_goes(basis: Basis | None) -> None:
    line = _claim_line(verified_using=_ABSENT)
    assert drop_comment_provenance(line, "verified_using", basis=basis) is None


def test_the_line_of_an_earlier_release_is_text() -> None:
    old = "Metadata provenance: size: Source: d | Evidence: not_measured"
    assert drop_comment_provenance(old, "size") == old
    assert not evidence_drop._may_hold_not_measured("Evidence: not_measured")


# The merge, end to end.


def _graph_with(comment: str, *extra: dict[str, Any]) -> list[dict[str, Any]]:
    return [_dataset(comment=comment), *extra]


def test_a_merged_value_drops_a_claim_lines_not_measured_entry(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    comment = _claim_line(verified_using=_ABSENT, name=_NAME)
    dataset, messages, _ = _merge(
        tmp_path, caplog, [_graph_with(comment), [_dataset(verifiedUsing=_HASH)]]
    )
    assert dataset["comment"] == _claim_line(name=_NAME)
    assert messages == [_info("verifiedUsing", "verified_using")]


def test_a_claim_line_among_other_lines_loses_only_its_entry(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    comment = "hello\n" + _claim_line(verified_using=_ABSENT, name="anything")
    dataset, messages, _ = _merge(
        tmp_path, caplog, [_graph_with(comment), [_dataset(verifiedUsing=_HASH)]]
    )
    assert dataset["comment"] == "hello\n" + _claim_line(name="anything")
    assert messages == [_info("verifiedUsing", "verified_using")]


def _v2_annotation() -> dict[str, Any]:
    statement = {
        "schema": FIELDS_SCHEMA_V2,
        "kind": FIELDS_KIND,
        "field": {"verified_using": claim_record(_ABSENT_CLAIM)},
    }
    return {
        "type": "Annotation",
        "spdxId": f"{_NS}#Annotation-1",
        "annotationType": "other",
        "contentType": "application/json",
        "subject": _dataset()["spdxId"],
        "statement": json.dumps(statement, sort_keys=True),
    }


def test_a_version_2_claim_for_a_superseded_absence_is_dropped(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The merge reads a version 2 statement: its ``not-measured`` claim goes
    when another fragment gives the value, with the one ``INFO:``, and the
    statement left empty goes with it."""
    annotation = _v2_annotation()
    dataset, messages, merged = _merge(
        tmp_path,
        caplog,
        [[_dataset(), annotation], [_dataset(verifiedUsing=_HASH)]],
    )
    assert dataset["@fields"] == []
    assert messages == [_info("verifiedUsing", "verified_using")]
    assert not [e for e in json.loads(merged)["@graph"] if e["type"] == "Annotation"]


def test_a_credential_in_a_claim_records_note_is_found() -> None:
    """The credential scan reads each string of a claim record whole."""
    annotation = _v2_annotation()
    url = "https://u:S3CRET@h.example/x"
    statement = json.loads(annotation["statement"])
    statement["field"]["verified_using"]["note"] = f"a | {url}"
    annotation["statement"] = json.dumps(statement)
    found = find_graph_credentials([annotation])  # one string
    assert [(one.pointer, one.value) for one in found] == [
        ("/statement/field/verified_using/note", f"a | {url}")
    ]
