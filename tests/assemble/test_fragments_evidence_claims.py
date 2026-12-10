# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the read side of the claim form in the fragment merge: the
provenance comment's two prefixes, the level test of an entry by its form,
and the drop of a superseded ``not-measured`` claim; and that a version 2
``fields`` statement is read by the merge.

See also: tests/assemble/test_fragments_evidence.py (today's form),
:mod:`pitloom.assemble.spdx3._provenance_comment`.
"""

# pylint: disable=missing-function-docstring,protected-access

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3 import _fragments_evidence as evidence_drop
from pitloom.assemble.spdx3._fragments_model_names import (
    _at_level,
    drop_comment_provenance,
)
from pitloom.assemble.spdx3._provenance_comment import (
    CLAIM_COMMENT_PREFIX,
    PROVENANCE_COMMENT_PREFIX,
    ProvenanceCommentLine,
    provenance_comment_parts,
    read_provenance_comment_line,
)
from pitloom.core.claim import (
    FIELDS_KIND,
    FIELDS_SCHEMA_V1,
    FIELDS_SCHEMA_V2,
    Claim,
    ClaimText,
    ParsedClaim,
    SourceRef,
    claim_record,
    claim_string,
    parse_claim_string,
)
from pitloom.core.evidence import DECLARED, NOT_MEASURED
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


# The comment's two prefixes.


@pytest.mark.parametrize(
    ("line", "prefix"),
    [
        (f"{PROVENANCE_COMMENT_PREFIX}a: b", PROVENANCE_COMMENT_PREFIX),
        (f"{CLAIM_COMMENT_PREFIX}a: b", CLAIM_COMMENT_PREFIX),
        ("Metadata provenance/2:a: b", None),
        ("Metadata provenance/3: a: b", None),
        ("Metadata provenance:a: b", None),
        ("Metadata provenance", None),
        (f" {CLAIM_COMMENT_PREFIX}a: b", None),
        (f"x{PROVENANCE_COMMENT_PREFIX}a: b", None),
    ],
    ids=["old", "claim", "no-space", "v3", "old-no-space", "stem", "indent", "mid"],
)
def test_a_line_is_read_by_its_prefix_only(line: str, prefix: str | None) -> None:
    found = read_provenance_comment_line(line)
    assert (None if found is None else found.prefix) == prefix
    if found is not None:
        assert found.parts == ["a: b"]
        assert found.with_parts(found.parts) == line


def test_the_old_reader_never_reads_a_claim_line() -> None:
    """Neither prefix starts the other: today's reader and its callers see
    no line of claim strings."""
    assert not CLAIM_COMMENT_PREFIX.startswith(PROVENANCE_COMMENT_PREFIX)
    assert not PROVENANCE_COMMENT_PREFIX.startswith(CLAIM_COMMENT_PREFIX)
    assert provenance_comment_parts(_claim_line(a="b")) is None
    assert provenance_comment_parts(f"{PROVENANCE_COMMENT_PREFIX}a: b") == ["a: b"]


def test_an_entry_is_read_by_the_line_form() -> None:
    old = ProvenanceCommentLine(PROVENANCE_COMMENT_PREFIX, [])
    new = ProvenanceCommentLine(CLAIM_COMMENT_PREFIX, [])
    assert old.entry(_ABSENT) == _ABSENT
    assert not isinstance(old.entry(_ABSENT), ParsedClaim)
    assert new.entry(_ABSENT) == parse_claim_string(_ABSENT, field="")


# The level test, by the form of the entry.


@pytest.mark.parametrize(
    ("entry", "evidence", "at"),
    [
        (ClaimText(_ABSENT), NOT_MEASURED, True),
        (parse_claim_string(_ABSENT, field=""), NOT_MEASURED, True),
        (ClaimText(_NAME), NOT_MEASURED, False),
        (ClaimText(claim_string(Claim(field="f", basis="declared"))), DECLARED, True),
        (ClaimText(_ABSENT + " | Zzz: x"), NOT_MEASURED, False),
        (ClaimText("Source: d"), "unknown-level", False),
        (ClaimText("Zzz: x"), "unknown-level", False),
        (_ABSENT, NOT_MEASURED, False),
        ("Source: not-measured.bin | Evidence: declared", NOT_MEASURED, False),
        (
            "Source: d | Evidence: not_measured | Reason: over-dataset-hash-size",
            NOT_MEASURED,
            True,
        ),
        ({"evidence": NOT_MEASURED}, NOT_MEASURED, True),
        (ClaimText("Zzz: x"), None, True),
        (3, NOT_MEASURED, False),
    ],
    ids=[
        "claim-text",
        "parsed",
        "claim-other",
        "claim-declared",
        "claim-unreadable",
        "claim-no-basis-unknown-level",
        "claim-unreadable-unknown-level",
        "unmarked-claim",
        "old-label",
        "old",
        "v1-entry",
        "any-level",
        "no-entry",
    ],
)
def test_the_level_is_read_by_the_entry_form(
    entry: object, evidence: str | None, at: bool
) -> None:
    assert _at_level(entry, evidence) is at


@pytest.mark.parametrize(
    ("text", "probe"),
    [
        ("Evidence: not_measured", True),
        ("Basis: not-measured", True),
        ("Basis: measured", False),
        (None, False),
    ],
    ids=["old", "claim", "neither", "none"],
)
def test_the_probe_passes_either_spelling(text: str | None, probe: bool) -> None:
    assert evidence_drop._may_hold_not_measured(text) is probe


# The drop of a comment entry.


def test_a_claim_line_loses_its_not_measured_entry_only() -> None:
    old = f"{PROVENANCE_COMMENT_PREFIX}verified_using: Source: d | Method: x"
    comment = "\n".join(["note", _claim_line(verified_using=_ABSENT, name=_NAME), old])
    kept = drop_comment_provenance(comment, "verified_using", evidence=NOT_MEASURED)
    assert kept == "\n".join(["note", _claim_line(name=_NAME), old])
    alone = drop_comment_provenance(
        _claim_line(verified_using=_ABSENT), "verified_using", evidence=NOT_MEASURED
    )
    assert alone is None


def test_a_claim_line_drops_any_entry_of_a_field_with_no_level() -> None:
    comment = _claim_line(verified_using=_ABSENT, name=_NAME)
    assert drop_comment_provenance(comment, "name") == _claim_line(
        verified_using=_ABSENT
    )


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


def test_an_old_entry_naming_not_measured_in_its_label_stays(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The wider probe lets it through; its form decides, and it states no
    level."""
    comment = f"{PROVENANCE_COMMENT_PREFIX}verified_using: Source: not-measured.bin"
    assert evidence_drop._may_hold_not_measured(comment)
    dataset, messages, _ = _merge(
        tmp_path, caplog, [_graph_with(comment), [_dataset(verifiedUsing=_HASH)]]
    )
    assert dataset["comment"] == comment
    assert messages == []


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


def test_an_annotation_probe_is_todays_not_measured_text_only(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """An annotation holding ``not-measured`` in another entry, and the
    level only as an escaped ``not_measured``, is not read: its entry stays."""
    statement = json.dumps(
        {
            "fields": {
                "name": "Source: not-measured notes",
                "verified_using": (
                    "Source: d | Evidence: not_measured | "
                    "Reason: over-dataset-hash-size"
                ),
            },
            "kind": "fields",
            "schema": FIELDS_SCHEMA_V1,
        },
        sort_keys=True,
    ).replace("not_measured", "not" + chr(92) + "u005fmeasured")
    assert NOT_MEASURED not in statement
    annotation = {**_v2_annotation(), "statement": statement}
    _, messages, merged = _merge(
        tmp_path,
        caplog,
        [[_dataset(), annotation], [_dataset(verifiedUsing=_HASH)]],
    )
    (kept,) = [e for e in json.loads(merged)["@graph"] if e["type"] == "Annotation"]
    assert json.loads(kept["statement"]) == json.loads(statement)
    assert messages == []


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


def test_a_credential_in_a_claim_records_note_is_not_found() -> None:
    """The credential scan reads each string of a version 2 claim record
    whole (no notes split); a version 1 entry's notes are split. A
    credential URL in a version 2 ``note`` is not found: a known gap of the
    present reader, pinned as it is, not wanted behaviour."""
    annotation = _v2_annotation()
    url = "https://u:S3CRET@h.example/x"
    statement = json.loads(annotation["statement"])
    statement["field"]["verified_using"]["note"] = f"a | {url}"
    annotation["statement"] = json.dumps(statement)
    assert not find_graph_credentials([annotation])  # one string: prose
    statement["schema"] = FIELDS_SCHEMA_V1
    statement["fields"] = statement.pop("field")
    annotation["statement"] = json.dumps(statement)
    found = find_graph_credentials([annotation])  # version 1: notes split
    assert [(one.pointer, one.value) for one in found] == [
        ("/statement/fields/verified_using/note", url)
    ]
