# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the versions of a ``fields`` statement, the reader of the
JSON record of a claim and the reader of a version 2 statement.

See also: :mod:`pitloom.core.claim._fields`, ``test_string_parse.py``
(the string's parser), ``test_problems.py`` (every code emitted).
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble.spdx3._provenance_encoders import PitloomV2Encoder
from pitloom.core.claim import (
    FIELDS_KIND,
    FIELDS_SCHEMA_V2,
    ChangeSteps,
    Claim,
    ClaimProblem,
    ParsedClaim,
    SourceOutcome,
    SourceRef,
    claim_record,
    parse_claim_record,
    parse_fields_statement_v2,
)
from pitloom.core.provenance import KNOWN_PROVENANCE_SCHEMAS
from tests.provenance_helpers import OLD_FIELDS_SCHEMA

pytestmark = pytest.mark.platform  # reads files of the repository

_ROOT = Path(__file__).parents[3]
_FULL = Claim(
    field="f",
    source=SourceRef(
        label="model.gguf", kind="artifact-content", location="l", container="c"
    ),
    package="p",
    asserter="sbom-tool",
    method="derived",
    technique="tensor-element-sum",
    tool="t==1",
    reference="set 1",
    basis="measured",
    reason="over-cap",
    budget="8",
    count="3",
    change=ChangeSteps(written="w", kinds=("respelled", "expanded")),
    superseded="s",
    rule="r",
    value="v",
    note="line\nbreak",
    resolutions=((1, "a"), (10, "b")),
    expansions=((2, "e"),),
)
_CLAIMS = {
    "full": _FULL,
    "bare": Claim(field="f"),
    "basis-only": Claim(field="f", basis="declared"),
    "written-only": Claim(field="f", change=ChangeSteps(written="w")),
    "source-only": Claim(field="f", source=SourceRef(label="")),
}


def _statement(**maps: Any) -> dict[str, Any]:
    return {"schema": FIELDS_SCHEMA_V2, "kind": FIELDS_KIND, **maps}


def _codes(problems: tuple[ClaimProblem, ...]) -> list[tuple[str, str]]:
    return [(item.code, item.place) for item in problems]


def test_the_url_is_the_encoders() -> None:
    assert FIELDS_SCHEMA_V2 == PitloomV2Encoder.schema_url


def test_version_2_is_the_only_configuration_choice() -> None:
    assert KNOWN_PROVENANCE_SCHEMAS == {"pitloom/2"}
    assert "pitloom/1" not in KNOWN_PROVENANCE_SCHEMAS


@pytest.mark.parametrize("name", sorted(_CLAIMS))
def test_the_record_reads_back_to_its_claim(name: str) -> None:
    claim = _CLAIMS[name]
    record = json.loads(json.dumps(claim_record(claim)))
    assert parse_claim_record(record, field="f") == ParsedClaim(claim=claim)


def test_the_element_is_given_not_read() -> None:
    parsed = parse_claim_record({"basis": "declared"}, field="g", element="urn:e")
    assert (parsed.claim.field, parsed.claim.element) == ("g", "urn:e")


#: A record that cannot be read whole: its problems, and the claim kept.
_BAD_RECORDS: dict[str, tuple[dict[str, Any], list[tuple[str, str]], Claim]] = {
    "v1-keys": (
        {"basis": "declared", "evidence": "not_measured", "resolution-1": "x"},
        [("unknown-key", "key[1]"), ("unknown-key", "key[2]")],
        Claim(field="f", basis="declared"),
    ),
    "unknown-key": (
        {"Basis": "declared", "zzz": "x"},
        [("unknown-key", "key[0]"), ("unknown-key", "key[1]")],
        Claim(field="f"),
    ),
    "not-a-string": (
        {"basis": 3, "note": ["n"], "expansion": {"1": 1}},
        [
            ("value-not-string", "basis"),
            ("value-not-string", "note"),
            ("value-not-string", "expansion[0]"),
        ],
        Claim(field="f"),
    ),
    "null": (
        {"basis": None, "source": None, "location": "l", "change": None},
        [
            ("value-not-string", "source"),
            ("no-source", "location"),
            ("value-not-string", "change"),
            ("value-not-string", "basis"),
        ],
        Claim(field="f"),
    ),
    "not-in-list": (
        {"asserter": "x", "basis": "unknown", "method": "Read", "kind": "k"},
        [
            ("no-source", "kind"),
            ("value-not-in-list", "asserter"),
            ("value-not-in-list", "method"),
            ("value-not-in-list", "basis"),
        ],
        Claim(field="f"),
    ),
    "kind-not-in-list": (
        {"source": "s", "kind": "k"},
        [("value-not-in-list", "kind")],
        Claim(field="f", source=SourceRef(label="s")),
    ),
    "no-source": (
        {"container": "c", "location": "l"},
        [("no-source", "container"), ("no-source", "location")],
        Claim(field="f"),
    ),
    "change-bad": (
        {"change": ["respelled", "respelled", "x"], "written": "w"},
        [("value-not-in-list", "change"), ("value-not-in-list", "change")],
        Claim(field="f", change=ChangeSteps(written="w", kinds=("respelled",))),
    ),
    "change-empty": (
        {"change": []},
        [("value-not-in-list", "change")],
        Claim(field="f"),
    ),
    "change-not-a-list": (
        {"change": "x"},
        [("value-not-string", "change")],
        Claim(field="f"),
    ),
}


@pytest.mark.parametrize(
    "record", [[], "x", None, 3], ids=["list", "str", "none", "int"]
)
def test_a_record_that_is_no_object_is_reported(record: Any) -> None:
    parsed = parse_claim_record(record, field="f", element="e")
    assert _codes(parsed.problems) == [("entry-not-object", "")]
    assert parsed.claim == Claim(field="f", element="e")


@pytest.mark.parametrize("name", sorted(_BAD_RECORDS))
def test_a_bad_record_is_reported_never_guessed(name: str) -> None:
    record, problems, claim = _BAD_RECORDS[name]
    parsed = parse_claim_record(record, field="f")
    assert _codes(parsed.problems) == problems
    assert parsed.claim == claim


def test_a_statement_reads_its_map() -> None:
    record = claim_record(_FULL)
    parsed = parse_fields_statement_v2(
        _statement(field={"b": record, "a": {"basis": "declared"}})
    )
    assert not parsed.problems
    assert list(parsed.claims) == ["a", "b"]
    assert parsed.claims["b"] == ParsedClaim(
        claim=dataclasses.replace(_FULL, field="b")
    )
    assert parsed.claims["a"].claim == Claim(field="a", basis="declared")


#: A version 2 statement that cannot be read whole, by what is wrong.
BAD_STATEMENTS: dict[str, object] = {
    "v1": {"schema": OLD_FIELDS_SCHEMA, "kind": FIELDS_KIND, "fields": {}},
    "not-an-object": [FIELDS_SCHEMA_V2],
    "kind": {"schema": FIELDS_SCHEMA_V2, "field": {"a": {}}},
    "map": _statement(field=[]),
    "map-empty": _statement(field={}),
    "legacy": _statement(legacy={"c": {"source": "m"}}),
    "key-type": _statement(field={1: {}, "a": {}}),
    "entries": _statement(field={"a": "x", "b": {"evidence": "x"}}),
    "both": _statement(field={"a": {}}, stand_in={"a": "stand-in-name"}),
    "record-values": _statement(field={"a": {"basis": 1}}),
    "plural-key": {"schema": FIELDS_SCHEMA_V2, "kind": FIELDS_KIND, "fields": {}},
    "outcome-list": _statement(source_outcome={"a": "Source: m"}),
    "outcome-empty": _statement(source_outcome=[]),
    "outcome-items": _statement(
        source_outcome=[
            1,
            "Source: m | Kind: artifact-content | Outcome: refused | Basis: x",
            "Kind: artifact-content | Reason: over-model-extract-size | "
            "Reason-Class: limit",
            "",
        ]
    ),
}
_STATEMENT_PROBLEMS: dict[str, list[tuple[str, str]]] = {
    "v1": [("statement-schema-wrong", "")],
    "not-an-object": [("statement-schema-wrong", "")],
    "kind": [("statement-kind-wrong", "kind")],
    "map": [("map-not-object", "field")],
    "map-empty": [("map-empty", "field")],
    "legacy": [("statement-key-unknown", "")],
    "key-type": [("key-not-string", "field")],
    "entries": [
        ("entry-not-object", "field[0]"),
        ("unknown-key", "field[1].key[0]"),
    ],
    "both": [
        ("key-in-both-maps", "field[0]"),
        ("key-in-both-maps", "stand_in[0]"),
    ],
    "record-values": [("value-not-string", "field[0].basis")],
    "plural-key": [("statement-key-unknown", "")],
    "outcome-list": [("list-not-array", "source_outcome")],
    "outcome-empty": [("list-empty", "source_outcome")],
    "outcome-items": [
        ("value-not-string", "source_outcome[0]"),
        ("unknown-key", "source_outcome[1].segment[4]"),
        ("source-missing", "source_outcome[2]"),
        ("outcome-missing", "source_outcome[2]"),
        ("no-source", "source_outcome[2].segment[1]"),
        ("empty-string", "source_outcome[3]"),
        ("source-missing", "source_outcome[3]"),
        ("outcome-missing", "source_outcome[3]"),
    ],
}


@pytest.mark.parametrize("name", sorted(BAD_STATEMENTS))
def test_a_bad_statement_is_reported_never_guessed(name: str) -> None:
    parsed = parse_fields_statement_v2(BAD_STATEMENTS[name])
    assert _codes(parsed.problems) == _STATEMENT_PROBLEMS[name]


def test_the_source_outcomes_are_read_in_order() -> None:
    """Each string of ``source_outcome`` parsed, in the order written; one
    that names no source or no outcome reads as no outcome."""
    texts = [
        "Source: b.pth | Kind: artifact-content | Outcome: refused | "
        "Reason: reader-not-run | Reason-Class: policy",
        "Source: a.gguf | Kind: artifact-content | Outcome: refused | "
        "Reason: over-model-extract-size | Reason-Class: limit | Note: n",
    ]
    parsed = parse_fields_statement_v2(_statement(source_outcome=texts))
    assert not parsed.problems
    found = [item.outcome for item in parsed.outcomes]
    assert found == [
        SourceOutcome(
            source=SourceRef(label="b.pth", kind="artifact-content"),
            outcome="refused",
            reason="reader-not-run",
        ),
        SourceOutcome(
            source=SourceRef(label="a.gguf", kind="artifact-content"),
            outcome="refused",
            reason="over-model-extract-size",
            note="n",
        ),
    ]
    items = parse_fields_statement_v2(BAD_STATEMENTS["outcome-items"]).outcomes
    assert [item.outcome is None for item in items] == [False, True, True]


def test_a_bad_entry_is_left_out() -> None:
    parsed = parse_fields_statement_v2(BAD_STATEMENTS["entries"])
    assert list(parsed.claims) == ["b"]
    assert parsed.claims["b"].claim == Claim(field="b")
    typed = parse_fields_statement_v2(BAD_STATEMENTS["key-type"])
    assert list(typed.claims) == ["a"]
