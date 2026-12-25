# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A claim Pitloom did not write with a bad entry of ``agrees``, or one that
would give such an entry, by each route that copies it: the entry is left
out with one ``WARNING:``, and nothing else is.

See also: :mod:`pitloom.core.agrees_left_out`.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3._conflict_written import written_record
from pitloom.assemble.spdx3.fragments import merge_fragments
from pitloom.core import claim as cm
from pitloom.core.agrees_left_out import say_bad_reason_class
from pitloom.core.base_model_statements import BaseStatement
from pitloom.core.config import FragmentConfig
from pitloom.core.creation import CreationMetadata
from pitloom.core.document import DocumentModel
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from pitloom.enrich.provenance_kit import BASE_FIELD
from pitloom.enrich.provenance_kit._runner import RunResult
from pitloom.logging_config import CODE_ATTR
from tests._assembling import build
from tests._base_model_steps import conflicts_of, met, read_model
from tests._kit_enrich import (
    compare_result,
    enrich_with,
    kit_claims,
    kit_model,
    scan_result,
)
from tests._merge_conflicts import (
    ELEMENT,
    annotation,
    claims_statement,
    document,
    element,
    merge,
)

pytestmark = [pytest.mark.platform, pytest.mark.handed_in_bad_data]

_CODE = "claim-invalid/agreeing-source"
_NAME = "openai-community/gpt2"
#: A claim an AI agent cannot make: as one that agrees, a bad entry.
_BAD = cm.Claim(
    field=BASE_FIELD,
    source=cm.SourceRef(label="review.md", kind=cm.KIND_CARD),
    asserter=cm.AI_AGENT,
    basis=cm.DECLARED,
)
_BAD_ENTRY = cm.Agreeing(source="z", asserter=cm.AI_AGENT, basis=cm.MEASURED)
_GOOD_ENTRY = cm.Agreeing(source="y")


def _warned(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if r.levelno >= logging.WARNING and getattr(r, CODE_ATTR, None) == _CODE
    ]


@pytest.mark.parametrize(
    "result",
    [scan_result(), compare_result("compare-finetune-confirmed.json", _NAME)],
    ids=["scan", "compare"],
)
def test_a_match_keeps_all_but_the_bad_entry(
    result: RunResult, caplog: pytest.LogCaptureFixture
) -> None:
    """Each claim is as with a sound card claim, less the entry."""
    sound = kit_model(_NAME)
    enrich_with(sound, result)
    assert all(c.agrees for c in kit_claims(sound))
    model = kit_model(_NAME)
    model.provenance[BASE_FIELD] = claims_entry(held=[_BAD])
    enrich_with(model, result)
    assert kit_claims(model) == [replace(c, agrees=()) for c in kit_claims(sound)]
    assert len(_warned(caplog)) == 1


def test_a_record_of_base_models_is_kept(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A source that agrees, one passed over and one of the relation held
    ahead each lose the bad entry alone."""
    model = met(tmp_path, read_model("org/a", "org/b"))
    good = model.provenance["base_model"]
    held = replace(_BAD, asserter=cm.ORIGINATOR, agrees=(_BAD_ENTRY, _GOOD_ENTRY))
    model.base_model_conflicts = (
        BaseStatement("org/a", _BAD),
        BaseStatement("org/x", held),
    )
    (record,) = conflicts_of(model)
    assert model.provenance["base_model"] == good
    assert [(c.claim.value, c.status) for c in record.candidates] == [
        ("org/a", cm.COEXISTING),
        ("org/b", cm.COEXISTING),
        ("org/x", cm.PASSED_OVER),
    ]
    assert [c.claim.agrees for c in record.candidates] == [(), (), (_GOOD_ENTRY,)]
    assert _warned(caplog)


def test_a_caller_s_claims_of_base_models_lose_the_bad_entry(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The caller's claim of the base model kept is copied to its entry."""
    model = read_model("org/a", "org/b")
    kept = replace(_BAD, asserter=cm.ORIGINATOR, agrees=(_BAD_ENTRY,))
    model.base_models = ["org/b"]
    model.provenance["base_model"] = claims_entry(held=[kept])
    entry = met(tmp_path, model).provenance["base_model"]
    assert isinstance(entry, cm.ClaimText)
    assert "review.md" in entry and "Agrees" not in entry
    assert len(_warned(caplog)) == 1


def test_a_project_s_record_is_written(caplog: pytest.LogCaptureFixture) -> None:
    def candidate(label: str, value: str, status: cm.CandidateStatus) -> cm.Candidate:
        claim = cm.Claim(
            field="version",
            source=cm.SourceRef(label=label, kind=cm.KIND_MANIFEST),
            asserter=cm.ORIGINATOR,
            basis=cm.DECLARED,
            value=value,
            agrees=(_BAD_ENTRY,) if label == "setup.py" else (),
        )
        slot = None if status == cm.PASSED_OVER else "version"
        return cm.Candidate(claim=claim, status=status, slot=slot)

    held = cm.ConflictRecord(
        field="version",
        candidates=(
            candidate("setup.py", "2", cm.SELECTED),
            candidate("setup.cfg", "1", cm.PASSED_OVER),
        ),
        rules=(("version", cm.RULE_SOURCE_ORDER),),
    )
    record = written_record(held, "version")
    assert record is not None
    assert [c.claim.agrees for c in record.candidates] == [(), ()]
    assert len(_warned(caplog)) == 1


_CLAIM = {
    "asserter": "other-party",
    "basis": "declared",
    "kind": "registry",
    "source": "PyPI",
    "agrees": [{"source": "z", "asserter": "ai-agent", "basis": "measured"}],
}


def _side(version: str) -> list[dict[str, object]]:
    note = annotation(claims_statement(version=_CLAIM), f"N{version}")
    return [element(software_packageVersion=version), note]


def test_a_merge_keeps_the_facets_of_the_claim(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A fragment's claim keeps its source, asserter and basis in the record,
    also when merged again; its own statement is as it was."""
    merged = merge(
        tmp_path,
        document("m"),
        [("a.json", _side("1")), ("b.json", [element(software_packageVersion="2")])],
    )
    record = merged.records[ELEMENT, "version"]
    claim = record.candidates[0].claim
    assert (claim.source and claim.source.label, claim.asserter, claim.basis) == (
        "PyPI",
        cm.OTHER_PARTY,
        cm.DECLARED,
    )
    assert claim.agrees == ()
    assert claims_statement(version=_CLAIM) in merged.statements
    assert len(_warned(caplog)) == 1


def test_a_record_of_an_earlier_merge_is_not_lost(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A record with a bad entry still says whose its values are when another
    value is merged in; one that nothing changes stays as written."""
    first = merge(
        tmp_path,
        document("m"),
        [("a.json", _side("1")), ("b.json", [element(software_packageVersion="2")])],
    )
    text = first.text.replace(
        '\\"source\\":\\"b.json\\"',
        '\\"agrees\\":[{\\"asserter\\":\\"ai-agent\\",\\"basis\\":\\"measured\\",'
        '\\"source\\":\\"z\\"}],\\"source\\":\\"b.json\\"',
    )
    assert text != first.text
    (tmp_path / "m.json").write_text(text, encoding="utf-8")
    again = document("n")
    merge_fragments(tmp_path, [FragmentConfig(path="m.json")], again)
    assert '\\"agrees\\"' in again.to_json()
    assert not _warned(caplog)[1:]
    third = merge(
        tmp_path,
        document("o"),
        [
            ("e/m.json", first._replace(text=text)),
            ("c.json", [element(software_packageVersion="3")]),
        ],
    )
    record = third.records[ELEMENT, "version"]
    labels = [c.claim.source and c.claim.source.label for c in record.candidates]
    assert labels == ["PyPI", "b.json", "c.json"]
    assert not any(c.claim.agrees for c in record.candidates)


@pytest.mark.parametrize(
    ("declared", "locked", "lock_claim"),
    [
        (["numpy==1.0"], None, None),
        (["numpy>=1.0"], ["numpy==2.0"], {"agrees": (_BAD_ENTRY,)}),
        (["numpy==2.0", "numpy<2"], ["numpy==2.0"], {"asserter": cm.AI_AGENT}),
    ],
    ids=["declared", "lock", "lock-claim-that-cannot-agree"],
)
def test_a_dependency_s_copied_claims_lose_the_bad_entry(
    declared: list[str],
    locked: list[str] | None,
    lock_claim: dict[str, Any] | None,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def claim(field: str, kind: cm.SourceKind) -> cm.Claim:
        return cm.Claim(
            field=field,
            source=cm.SourceRef(label="r.md", kind=kind),
            asserter=cm.ORIGINATOR,
            basis=cm.DECLARED,
        )

    listing = claim("dependencies", cm.KIND_MANIFEST)
    if locked is None:
        listing = replace(listing, agrees=(_BAD_ENTRY,))
    project = ProjectMetadata(name="p", version="1", dependencies=declared)
    project.provenance["dependencies"] = claims_entry(held=[listing])
    if locked is not None and lock_claim is not None:
        lock = claim("locked_dependencies", cm.KIND_LOCK_FILE)
        project.locked_dependencies = locked
        project.provenance["locked_dependencies"] = claims_entry(
            held=[replace(lock, **lock_claim)]
        )
    creation = CreationMetadata(creation_datetime="2026-01-01T00:00:00Z")
    build(DocumentModel(project=project, creation_metadata=creation), offline=True)
    assert _warned(caplog)


def test_an_invalid_claim_of_a_caller_s_entry_is_not_checked_again(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Only its bad entry goes; what else it breaks is as the caller gave it."""
    model = read_model("org/a", "org/b")
    model.base_models = ["org/b"]
    given = replace(_BAD, agrees=(_BAD_ENTRY,))
    model.provenance["base_model"] = claims_entry(held=[given])
    entry = met(tmp_path, model).provenance["base_model"]
    assert entry == claims_entry(held=[_BAD])
    assert len(_warned(caplog)) == 1


@pytest.mark.parametrize("order", [1, -1], ids=["bad-first", "sound-first"])
def test_the_sound_copy_of_a_record_is_kept(
    tmp_path: Path, order: int, caplog: pytest.LogCaptureFixture
) -> None:
    sound = merge(
        tmp_path,
        document("m"),
        [("a.json", _side("1")), ("b.json", [element(software_packageVersion="2")])],
    )
    text = sound.text.replace(
        '\\"source\\":\\"b.json\\"',
        '\\"agrees\\":[{\\"asserter\\":\\"ai-agent\\",\\"basis\\":\\"measured\\",'
        '\\"source\\":\\"z\\"}],\\"source\\":\\"b.json\\"',
    )
    assert text != sound.text
    caplog.clear()
    copies = [("p.json", sound._replace(text=text)), ("q.json", sound)]
    again = merge(tmp_path, document("n"), copies[::order])
    assert not again.records[ELEMENT, "version"].candidates[1].claim.agrees
    assert not any(
        '"agrees":[{"asserter":"ai-agent"' in s for s in again.statements[1:]
    )
    assert len(_warned(caplog)) == 1


def test_each_broken_rule_of_a_reason_class_is_said_for_its_source(
    caplog: pytest.LogCaptureFixture,
) -> None:
    claim = cm.Claim(field="version", source=cm.SourceRef(label="a.txt", kind="card"))
    with caplog.at_level(logging.WARNING):
        for rules in ("reason-class-wrong", "reason-class-missing"):
            say_bad_reason_class(claim, rules)
            say_bad_reason_class(claim, rules)
    lines = [
        r.getMessage()
        for r in caplog.records
        if getattr(r, CODE_ATTR, None) == "claim-invalid/reason-class"
    ]
    assert len(lines) == 2
    assert all("FILE=a.txt: " in line for line in lines)
