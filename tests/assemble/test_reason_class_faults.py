# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A bad or absent reason class costs only the class: a library caller's
claim, a fact written with and without it, a badly shaped one, and a
credential written as one.

See also: ``tests/assemble/test_fragments_reason_class.py`` (a fragment's).
"""

from __future__ import annotations

import json
import logging
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_project_sbom
from pitloom.assemble.spdx3.dataset import written_provenance
from pitloom.core import claim as cm
from pitloom.core.claim.conflict import conflict_statement, parse_conflict_statement
from pitloom.core.claim.entry import entry_claims
from pitloom.core.claim.text_edit import (
    classed_claim_text,
    contained_claim_text,
    cut_claim_text,
)
from pitloom.core.config import PitloomConfig
from pitloom.core.dataset_metadata import DatasetMetadata
from pitloom.core.project import ProjectMetadata
from pitloom.export._spdx3_credentials._find import find_graph_credentials
from pitloom.logging_config import CODE_ATTR
from tests._license_graph import fragment_graph
from tests._merge_conflicts import (
    Merged,
    annotation,
    claim_line,
    claims_statement,
    document,
    element,
    merge,
)

pytestmark = [pytest.mark.platform, pytest.mark.handed_in_bad_data]

_CLAIM = cm.Claim(
    field="version",
    source=cm.SourceRef(label="a.txt", kind="artifact-content"),
    asserter="originator",
    basis="declared",
    reason="near-miss",
    value="v",
)
_CLASSED = cm.claim_string(_CLAIM)
_CLASSLESS = _CLASSED.replace(" | Reason-Class: inconclusive", "")
_WRONG = _CLASSED.replace("Reason-Class: inconclusive", "Reason-Class: fault")
_OUTCOME = (
    "Source: m.gguf | Kind: artifact-content | Outcome: refused | "
    "Reason: reader-not-run"
)


def _codes(caplog: pytest.LogCaptureFixture) -> list[object]:
    said = [r for r in caplog.records if r.levelno >= logging.WARNING]
    return [getattr(r, CODE_ATTR, None) for r in said]


@pytest.mark.parametrize("text", [_CLASSLESS, _WRONG], ids=["missing", "wrong"])
def test_a_callers_claim_string_with_a_bad_class_is_written(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, text: str
) -> None:
    """One warning, and the output has the class of the reason."""
    assert text != _CLASSED
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "1"\n', encoding="utf-8"
    )
    entry = cm.ClaimText(text)
    metadata = ProjectMetadata(
        name="demo", version="1", provenance={"version": entry, "name": entry}
    )
    caplog.set_level(logging.WARNING)

    sbom = generate_project_sbom(
        tmp_path,
        project_metadata=metadata,
        offline=True,
        pitloom_config=PitloomConfig(),
    )

    ours = [code for code in _codes(caplog) if str(code).startswith("claim")]
    assert ours == ["claim-invalid/reason-class"]
    assert "Reason-Class: inconclusive" in sbom and "Reason-Class: fault" not in sbom


@pytest.mark.parametrize("text", [_CLASSLESS, _WRONG], ids=["missing", "wrong"])
def test_a_claim_string_with_a_bad_class_reads_and_edits(text: str) -> None:
    held = cm.ClaimText(text)
    claims = entry_claims(held)
    assert claims is not None and claims[0].reason == "near-miss"
    assert "Change: cut" in cut_claim_text(held)
    assert "Container: w.whl" in contained_claim_text(held, "a.txt", "w.whl")
    assert "Source: b.txt" in cm.relabel_claim_text(held, "a.txt", "b.txt")
    assert classed_claim_text(held)[0] == _CLASSED


@pytest.mark.parametrize(
    ("tail", "kept"),
    [
        (
            "Reason: later-word | Reason-Class: a | Reason-Class: b",
            " | Reason-Class: a",
        ),
        ("Reason-Class: a", ""),
    ],
    ids=["later-reason", "no-reason"],
)
def test_classed_claim_text_without_a_derived_class(tail: str, kept: str) -> None:
    head = "Source: a"
    reason = tail.partition(" | ")[0] if tail.startswith("Reason: ") else ""
    text, rules = classed_claim_text(cm.ClaimText(f"{head} | {tail}"))
    assert text == " | ".join(filter(None, [head, reason])) + kept
    assert rules.startswith("reason-class-")


def _fragment(classed: bool, name: str = "N1") -> list[dict[str, Any]]:
    """One fact in a comment (a claim entry, a claim line, an outcome line)
    and in a ``fields/2`` statement."""
    claim = _CLASSED if classed else _CLASSLESS
    outcome = _OUTCOME + (" | Reason-Class: policy" if classed else "")
    record: dict[str, Any] = dict(cm.claim_record(_CLAIM))
    if not classed:
        del record["reason_class"]
    statement = json.loads(claims_statement(version=record))
    statement["source_outcome"] = [outcome]
    comment = f"{claim_line('version', claim)}\n{claim}\nSource outcome/1: {outcome}"
    return [element(comment=comment), annotation(json.dumps(statement), name)]


def _held(merged: Merged) -> tuple[str, list[Any]]:
    comment = next(
        e["comment"] for e in merged.elements.values() if e["spdxId"].endswith("#P")
    )
    return comment, [json.loads(s) for s in merged.statements]


@pytest.mark.parametrize("order", [(False, True), (True, False)], ids=["on", "no"])
def test_one_fact_with_and_without_its_class_is_one(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    order: tuple[bool, bool],
) -> None:
    caplog.set_level(logging.WARNING)
    fragments = [(f"{i}.json", _fragment(c)) for i, c in enumerate(order)]

    merged = merge(tmp_path, document("base"), fragments)

    alone = merge(tmp_path / "alone", document("base"), [("0.json", _fragment(True))])
    assert _held(merged) == _held(alone)
    assert _codes(caplog) == ["claim-invalid/reason-class"]  # the old one's


def test_a_renumbered_annotation_without_its_class_is_one(tmp_path: Path) -> None:
    other = annotation(claims_statement(name={"source": "b.txt"}), "N1")
    second = [element(), other, _fragment(True, "N2")[1]]
    merged = merge(
        tmp_path,
        document("base"),
        [("0.json", _fragment(False)), ("1.json", second)],
    )
    held = [s for s in merged.statements if "near-miss" in s]
    assert len(held) == 1 and "reason_class" in held[0]


def _conflict(classed: bool) -> str:
    one = replace(_CLAIM, field="license")
    record = cm.ConflictRecord(
        field="license",
        candidates=(
            cm.Candidate(claim=one, status="passed-over", fragment="a.json"),
            cm.Candidate(
                claim=replace(one, value="w"), status="passed-over", fragment="b.json"
            ),
        ),
        no_conclusion="several-texts",
    )
    statement: Any = conflict_statement(record)
    if not classed:
        del statement["reason_class"]
        for candidate in statement["candidate"]:
            del candidate["reason_class"]
    return json.dumps(statement, sort_keys=True)


@pytest.mark.parametrize("order", [(False, True), (True, False)], ids=["on", "no"])
def test_one_conflict_record_with_and_without_classes_is_one(
    tmp_path: Path, order: tuple[bool, bool]
) -> None:
    fragments = [
        (f"{i}.json", [element(), annotation(_conflict(c), "C1")])
        for i, c in enumerate(order)
    ]
    merged = merge(tmp_path, document("base"), fragments)
    assert [json.loads(s) for s in merged.statements] == [json.loads(_conflict(True))]


@pytest.mark.parametrize("bad", [5, None, ["limit"]], ids=["number", "null", "list"])
def test_a_class_that_is_no_text_costs_the_class(bad: object) -> None:
    record: dict[str, Any] = {**cm.claim_record(_CLAIM), "reason_class": bad}
    parsed = cm.parse_claim_record(record, field="version")
    assert [p.code for p in parsed.problems] == ["reason-class-malformed"]
    statement = json.loads(_conflict(True))
    statement["reason_class"] = bad
    found = parse_conflict_statement(statement)
    assert [p.code for p in found.problems] == ["reason-class-malformed"]
    assert found.usable_record is not None


@pytest.mark.parametrize(
    "segment",
    [
        "Reason-Class: inconclusive | Reason-Class: inconclusive",
        "Reason-Class:inconclusive",
        "Reason-Class",
        "Reason-Class: a|b",
    ],
    ids=["twice", "no-space", "no-colon", "bar"],
)
def test_a_badly_written_class_segment_costs_the_class(segment: str) -> None:
    claim = f"{_CLASSLESS} | {segment}"
    codes = {p.code for p in cm.parse_claim_string(claim, field="version").problems}
    assert "reason-class-malformed" in codes
    assert all(code.startswith("reason-class-") for code in codes)
    outcomes = cm.outcome_text_problems(f"{_OUTCOME} | {segment}")
    assert outcomes and all(p.code.startswith("reason-class-") for p in outcomes)


_SECRET = "https://user:dummy-pass@example.com/x"


@pytest.mark.parametrize(
    "comment",
    [
        claim_line("name", f"{_CLASSLESS} | Reason-Class: {_SECRET}"),
        claim_line("name", f"{_CLASSLESS} | Reason-Class:{_SECRET}"),
        claim_line("name", f"{_CLASSED} | Reason-Class: {_SECRET}"),
        f"Source outcome/1: {_OUTCOME} | Reason-Class: {_SECRET}",
        f"Source outcome/1: {_OUTCOME} | Reason-Class: {_SECRET}"
        " | Reason-Class: policy",
    ],
    ids=["claim", "no-space", "second", "outcome", "first-of-two"],
)
def test_a_credential_written_as_a_class_is_found(comment: str) -> None:
    graph = fragment_graph([element(comment=comment)])["@graph"]
    found = find_graph_credentials(graph)
    assert found
    assert not find_graph_credentials(
        fragment_graph([element(comment=claim_line("name", _CLASSED))])["@graph"]
    )


_SIZE = cm.Claim(
    field="byte_size",
    source=cm.SourceRef(label="a.json", kind="artifact-content"),
    asserter="sbom-author",
    basis="declared",
)


@pytest.mark.parametrize(
    ("segment", "rule"),
    [
        ("Reason-Class: limit", "reason-class-without-reason"),
        ("Reason-Class:limit", "reason-class-malformed"),
    ],
)
def test_a_class_lost_as_an_entry_is_rebuilt_is_said_once(
    caplog: pytest.LogCaptureFixture, segment: str, rule: str
) -> None:
    """A size too large to write gives its entry anew, from the claims of
    the caller's string: the class goes with the string."""
    text = cm.ClaimText(f"{cm.claim_string(_SIZE)} | {segment}")
    meta = DatasetMetadata(name="d", byte_size=2**60, provenance={"byte_size": text})
    first = written_provenance(meta)
    assert written_provenance(meta) == first
    assert "Reason-Class: limit" in first["byte_size"]
    assert "over-size-number-limit" in first["byte_size"]
    assert _codes(caplog) == ["claim-invalid/reason-class"]
    assert rule in caplog.text


def test_a_sound_entry_read_is_not_said(caplog: pytest.LogCaptureFixture) -> None:
    assert entry_claims(cm.ClaimText(_CLASSED)) is not None
    assert not _codes(caplog)
