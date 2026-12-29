# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for pitloom.assemble.spdx3._ai_conflicts: the conflicts of a
model's base models in an SBOM (``conflict/2``), their ids beside those of a
project's metadata, and the rule, or who agrees, on the package's entry.

See also: tests/core/test_base_model_conflict.py (each record) and
tests/assemble/test_metadata_conflict_records.py (a project's metadata).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import ast
import json
import logging
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

import pitloom
from pitloom.assemble.spdx3._ai_conflicts import add_base_model_conflicts
from pitloom.assemble.spdx3._conflict_written import with_agrees, with_note, with_rule
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_caller import mark_read
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_model_statements import BaseStatement
from pitloom.core.claim.conflict import parse_conflict_statement, record_escaped
from pitloom.core.claim.entry import entry_claims
from pitloom.core.document import DocumentModel
from pitloom.core.field_conflict import (
    ConflictSide,
    source_order_conflict,
)
from pitloom.core.internal_error import InternalError
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.project import ProjectMetadata
from tests._assembling import build, build_model
from tests._author_routes import CREATED
from tests._base_model_steps import Steps, claims_in, met, read_model
from tests._claim_entries import words_entry

_ROOT = Path(pitloom.__file__).parent


def _graph(text: str) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(text)["@graph"]
    return graph


def _statements(graph: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    """The statement of each Annotation of *kind*, with its id and subject."""
    return [
        {**said, "id": one["spdxId"].partition("#")[2], "of": one["subject"]}
        for one in graph
        if one["type"] == "Annotation"
        and (said := json.loads(one["statement"]))["kind"] == kind
    ]


def _side(source: str, value: str) -> ConflictSide:
    claim = cm.Claim(
        field="version",
        source=cm.SourceRef(label=source, kind=cm.KIND_MANIFEST, location="version"),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )
    return ConflictSide(value, claims_entry(claim))


def test_one_count_of_ids_for_a_project_and_its_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The metadata's record first, then each model's, of the base models
    and of the relation; the same in each run."""
    metadata = ProjectMetadata(name="demo", version="2")
    metadata.provenance["version"] = _side("setup.py", "2").entry
    differ = source_order_conflict("version", _side("setup.py", "2"), _side("x", "1"))
    metadata.field_conflicts["version"] = (differ,)

    def model(name: str) -> AiModelMetadata:
        tags = Steps.tags("org/a", "finetune", "quantized")
        read = read_model("org/a", "org/q")
        held = met(tmp_path, read, tags, Steps.caller(["org/a", name]))
        return replace(held, name=f"org/{name}")

    document = DocumentModel(project=metadata, ai_models=[model("x"), model("y")])
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    texts = [build(document).to_json() for _ in range(2)]
    assert texts[0] == texts[1]
    graph = _graph(texts[0])
    found = _statements(graph, "conflict")
    assert [(one["id"], one["field"]) for one in found] == [
        ("Annotation-conflict-1", "version"),
        ("Annotation-conflict-2", "base_model"),
        ("Annotation-conflict-3", "base_model_relation"),
        ("Annotation-conflict-4", "base_model"),
        ("Annotation-conflict-5", "base_model_relation"),
    ]
    assert len({one["of"] for one in found}) == 3
    entries = [one["field"] for one in _statements(graph, "fields")]
    chosen = [one["base_model"] for one in entries if "base_model" in one]
    assert [claim["rule"] for one in chosen for claim in one] == ["source-order"] * 4
    assert len({one["spdxId"] for one in graph if "spdxId" in one}) == len(
        [one for one in graph if "spdxId" in one]
    )
    for one in found:
        said = {key: value for key, value in one.items() if key not in ("id", "of")}
        assert said["schema"].endswith("/conflict/2")
        assert not parse_conflict_statement(said).problems


@pytest.mark.parametrize(
    ("steps", "rules"),
    [
        ([Steps.weights("gpt2")], ["basis-order"]),
        ([Steps.card("base_model: []")], ["strength"]),
        ([Steps.caller(["org/z", "org/y"])], ["source-order"] * 2),
        ([Steps.card("base_model: org/b")], [None, None]),
    ],
    ids=["basis-order", "strength", "source-order", "no-rule"],
)
def test_the_entry_names_the_rule_of_the_record(
    tmp_path: Path, steps: list[Any], rules: list[str | None]
) -> None:
    """At each detail: the claim that stands is one claim in both; where
    each stands, neither has a rule."""
    model = met(tmp_path, read_model("org/a"), *steps)
    graph = _graph(build_model(model, CREATED).to_json())
    (record,) = _statements(graph, "conflict")
    (fields,) = [one["field"] for one in _statements(graph, "fields")]
    entry = fields["base_model"]
    claims = entry if isinstance(entry, list) else [entry]
    assert [claim.get("rule") for claim in claims] == rules
    stand = [one for one in record["candidate"] if one["status"] != "passed-over"]
    assert [one.get("rule") for one in stand] == rules
    # The caller's object is not written.
    assert not [claim for claim in claims_in(model, "base_model") if claim.rule]


@pytest.mark.parametrize(
    ("steps", "rule"),
    [
        ([Steps.card("base_model: org/b")], "strength"),
        ([Steps.card("base_model: org/b"), Steps.weights("gpt2")], "basis-order"),
    ],
    ids=["strength", "basis-order"],
)
def test_a_card_s_entry_is_kept_for_its_rule(
    tmp_path: Path, steps: list[Any], rule: str
) -> None:
    """Of a plain claim the default detail writes no entry."""
    model = met(tmp_path, read_model(), *steps)
    if rule == "basis-order":
        model.base_model_conflicts = model.base_model_conflicts[-2:]
    graph = _graph(build_model(model, CREATED).to_json())
    (fields,) = [one["field"] for one in _statements(graph, "fields")]
    assert (fields["base_model"]["source"], fields["base_model"]["rule"]) == (
        "README.md",
        rule,
    )


def test_who_agrees_is_on_the_entry_when_one_value_is_left(tmp_path: Path) -> None:
    """The claim read from the same place alone; no record."""
    model = met(tmp_path, read_model("org/a", "org/me"))
    first, second = claims_in(model, "base_model")
    other = replace(first, source=cm.SourceRef(label="c.md", kind=cm.KIND_CARD))
    model.base_model_conflicts = (
        BaseStatement("org/a", first),
        BaseStatement("org/A", other),
    )
    graph = _graph(build_model(model, CREATED).to_json())
    assert not _statements(graph, "conflict")
    (fields,) = [one["field"] for one in _statements(graph, "fields")]
    agrees = [claim.get("agrees") for claim in fields["base_model"]]
    assert [one["source"] for one in agrees[0]] == ["c.md"] and agrees[1] is None
    # No entry, none made: a source that agrees adds no claim of its own.
    ctx: Any = None
    assert not add_base_model_conflicts("id", "org/me", model, ctx, {})
    # An entry that has no such claim, or is none, is as it was.
    stands = replace(first, agrees=(cm.Agreeing(source="c.md"),))
    for entry in ("by hand", claims_entry(second)):
        assert with_agrees(entry, stands) is entry
    # Of two claims read from one place, the first.
    named = with_agrees(claims_entry(first, first), stands)
    assert isinstance(named, cm.ClaimText)
    assert [bool(claim.agrees) for claim in entry_claims(named) or ()] == [True, False]


def test_who_agrees_keeps_that_entry_alone(tmp_path: Path) -> None:
    """At the default detail, of a claim no other rule keeps; the other
    entries of the source that agrees are left out as before."""
    model = met(tmp_path, read_model(), Steps.card("base_model: org/a"))
    (claim,) = claims_in(model, "base_model")
    model.provenance["description"] = claims_entry(replace(claim, field="description"))
    model.description = "d"
    other = replace(claim, source=cm.SourceRef(label="README.md", kind=cm.KIND_CARD))
    model.base_model_conflicts = (BaseStatement("org/A", other),)
    text = build_model(model, CREATED).to_json()
    graph = _graph(text)
    (fields,) = [one["field"] for one in _statements(graph, "fields")]
    assert [one["source"] for one in fields.pop("base_model")["agrees"]] == [
        "README.md"
    ]
    assert not fields and "Agrees: README.md" in text


def test_two_releases_written_alike_leave_one_value_the_file_agrees_with() -> None:
    """The one input known that leaves one: a caller names two releases of
    one display name in its own words, the file one of them."""
    first, second = (BaseDetail(True, version=one) for one in "12")
    model = read_model("A")
    model.base_model_details = {0: first}
    mark_read(model)
    model.base_models = ["A", "A"]
    model.base_model_details = {0: first, 1: second}
    log = replace(caller_claim("base_model"), note="from our log")
    source = cm.SourceRef(label="log.txt", kind=cm.KIND_CALLER)
    each = replace(log, source=source)
    model.provenance["base_model"] = claims_entry(each, each)
    graph = _graph(build_model(model, CREATED).to_json())
    assert not _statements(graph, "conflict")
    (entry,) = [one["field"]["base_model"] for one in _statements(graph, "fields")]
    agrees = [[one["source"] for one in claim.get("agrees", ())] for claim in entry]
    assert agrees == [["m.gguf"], []]
    links = [e for e in graph if e.get("relationshipType") == "descendantOf"]
    assert len(links) == 2


def test_the_words_a_claim_has_are_in_its_note_once(tmp_path: Path) -> None:
    """A caller's own, of two base models it takes out later."""
    model = read_model("org/a", "org/b", "org/c")
    model.base_model_relations_at = {0: ("merge",), 1: ("finetune",), 2: ("merge",)}
    words = words_entry("base_model_relation", "from our log")
    model.provenance["base_model_relation"] = words
    steps = Steps.card("base_model: org/a"), Steps.caller(["org/a"])
    text = build_model(met(tmp_path, model, *steps), CREATED).to_json()
    (entry,) = [
        one["field"]["base_model_relation"]
        for one in _statements(_graph(text), "fields")
    ]
    (claim,) = entry if isinstance(entry, list) else [entry]
    assert claim["note"] == (
        "from our log, finetune of the base model org/b, which is not linked, "
        "merge of the base model org/c, which is not linked"
    )


def test_a_note_goes_on_the_claim_read_from_its_place_else_on_its_own() -> None:
    """After the ``Note`` it has; a caller's own claim stays."""
    source = cm.SourceRef(label="hub", kind=cm.KIND_REGISTRY, location="#/tags/0")
    held = cm.Claim(
        field="base_model_relation",
        source=source,
        asserter=cm.OTHER_PARTY,
        basis=cm.DECLARED,
        note="cut",
    )
    other = replace(held, source=replace(source, location="#/tags/1"))

    def notes(entry: str) -> list[tuple[str | None, str | None]]:
        found = with_note(entry, held, "words")
        assert isinstance(found, cm.ClaimText)
        return [
            (claim.source.kind if claim.source else None, claim.note)
            for claim in entry_claims(found) or ()
        ]

    registry = cm.KIND_REGISTRY
    assert notes("") == notes(" ") == [(registry, "cut, words")]
    mine = words_entry(held.field, "mine")
    assert notes(mine) == [(cm.KIND_CALLER, "mine"), (registry, "cut, words")]
    both = [(registry, "cut"), (registry, "cut, words")]
    assert notes(claims_entry(other, held)) == both
    assert notes(claims_entry(other)) == both
    # A caller's hand-written claim that breaks a rule is as it was.
    bare = cm.Claim(field=held.field, source=cm.SourceRef(label="my notes"))
    assert notes(claims_entry(held, held=[bare])) == [
        (None, None),
        (registry, "cut, words"),
    ]
    assert notes(claims_entry(held=[bare])) == [(None, None), (registry, "cut, words")]
    agreeing = replace(held, agrees=(cm.Agreeing(source="k"),))
    found = with_agrees(claims_entry(held, held=[bare]), agreeing)
    assert isinstance(found, cm.ClaimText)
    assert [len(claim.agrees) for claim in entry_claims(found) or ()] == [0, 1]
    ruled = replace(held, rule=cm.RULE_SOURCE_ORDER)
    stands = cm.Candidate(claim=ruled, status=cm.SELECTED, slot=held.field)
    record = cm.ConflictRecord(field=held.field, candidates=(stands,), rules=())
    found = with_rule(claims_entry(held, held=[bare]), record)
    assert isinstance(found, cm.ClaimText)
    assert entry_claims(found) == (bare, ruled)
    with pytest.raises(InternalError):
        claims_entry(bare)
    with pytest.raises(InternalError):
        claims_entry(held=[])


def test_an_escaped_character_of_a_record_is_said_of_the_model(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Also one of its source alone, which no package shows."""
    model = met(tmp_path, read_model("org/a"), Steps.card("base_model: org/b"))
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        build_model(model, CREATED)
        assert not caplog.records
        *held, last = model.base_model_conflicts
        source = cm.SourceRef(label="c\u202e.md", kind=cm.KIND_CARD)
        odd = last._replace(text="org/me", claim=replace(last.claim, source=source))
        model.base_model_conflicts = (*held, odd)
        text = build_model(model, CREATED).to_json()
    assert "\u202e" not in text
    said = [r.getMessage() for r in caplog.records if "text-unsafe" in str(vars(r))]
    assert len(said) == 1 and "statement" in said[0]


def test_a_record_is_escaped_for_any_of_its_strings() -> None:
    """A place in a list, and one that agrees, too."""
    source = cm.SourceRef(label="a", kind=cm.KIND_CARD, location=("x", "y"))
    claim = cm.Claim(field="version", source=source, value="1")
    for odd, escaped in (
        (claim, False),
        (replace(claim, source=replace(source, location=("x", "\u202e"))), True),
        (replace(claim, agrees=(cm.Agreeing(source="\u202e"),)), True),
    ):
        one = cm.Candidate(claim=odd, status=cm.PASSED_OVER)
        record = cm.ConflictRecord(field="version", candidates=(one,), rules=())
        assert record_escaped(record) is escaped


def test_nothing_writes_conflict_1() -> None:
    """A caller of its writer is a second form for a reader to know."""
    for path in sorted((_ROOT / "assemble").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call):
                name = getattr(node.func, "id", getattr(node.func, "attr", None))
                assert name != "build_conflict_annotation", path


def test_the_claims_of_a_list_a_caller_unset_are_in_no_record(tmp_path: Path) -> None:
    """The file states ``org/a``, a caller unsets it, a card states
    ``org/b``: the entry and the one edge are the card's."""
    steps = Steps.caller(None), Steps.card("base_model: org/b")
    model = met(tmp_path, read_model("org/a"), *steps)
    graph = _graph(build_model(model, CREATED).to_json())
    assert not _statements(graph, "conflict")
    assert [e["name"] for e in graph if e["type"] == "ai_AIPackage"] == [
        "org/b",
        "org/me",
    ]
    claims = claims_in(model, "base_model")
    assert [one.source.label for one in claims if one.source] == ["README.md"]
