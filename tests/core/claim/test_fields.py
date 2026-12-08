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

from pitloom.assemble.spdx3._provenance_encoders import PitloomV1Encoder
from pitloom.core.claim import (
    FIELDS_KIND,
    FIELDS_SCHEMA_V1,
    FIELDS_SCHEMA_V2,
    ChangeSteps,
    Claim,
    ClaimProblem,
    ParsedClaim,
    SourceRef,
    claim_record,
    fields_statement_version,
    parse_claim_record,
    parse_fields_statement_v2,
)
from pitloom.core.provenance import KNOWN_PROVENANCE_SCHEMAS
from pitloom.export._spdx3_credentials._fields import PROVENANCE_SCHEMA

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
    basis="measured",
    reason="over-cap",
    budget="8",
    count="3",
    change=ChangeSteps(written="w", kinds=("respelled", "expanded")),
    superseded="s",
    rule="r",
    value="v",
    note="line\nbreak",
    resolutions=("a", "b"),
    expansions=("e",),
)
_CLAIMS = {
    "full": _FULL,
    "bare": Claim(field="f"),
    "basis-only": Claim(field="f", basis="declared"),
    "written-only": Claim(field="f", change=ChangeSteps(written="w")),
    "source-only": Claim(field="f", source=SourceRef(label="")),
}
_V1_ENTRY = {"source": "pyproject.toml", "location": "project.name"}


def _statement(**maps: Any) -> dict[str, Any]:
    return {"schema": FIELDS_SCHEMA_V2, "kind": FIELDS_KIND, **maps}


def _codes(problems: tuple[ClaimProblem, ...]) -> list[tuple[str, str]]:
    return [(item.code, item.place) for item in problems]


@pytest.mark.parametrize(
    ("statement", "version"),
    [
        ({"schema": FIELDS_SCHEMA_V1}, 1),
        ({"schema": FIELDS_SCHEMA_V2, "fields": {"f": {"evidence": "x"}}}, 2),
        ({"schema": FIELDS_SCHEMA_V2 + "/"}, None),
        ({"schema": 2}, None),
        ({"kind": FIELDS_KIND, "fields": {}}, None),
        ([FIELDS_SCHEMA_V2], None),
        (FIELDS_SCHEMA_V2, None),
    ],
    ids=["v1", "v2-keys-ignored", "near", "number", "no-schema", "list", "text"],
)
def test_the_version_is_the_schema_alone(statement: object, version: int) -> None:
    assert fields_statement_version(statement) == version


def test_the_three_version_1_urls_are_one() -> None:
    """The version 1 URL is written in three places; they are equal."""
    assert FIELDS_SCHEMA_V1 == PitloomV1Encoder.schema_url == PROVENANCE_SCHEMA


def test_version_2_is_no_configuration_choice_nor_in_a_message() -> None:
    assert "pitloom/2" not in KNOWN_PROVENANCE_SCHEMAS
    assert FIELDS_SCHEMA_V2 not in KNOWN_PROVENANCE_SCHEMAS
    texts = [
        *(_ROOT / "src" / "pitloom" / "messages").rglob("*.py"),
        *(_ROOT / "docs").glob("message-codes*.md"),
    ]
    assert texts
    for path in texts:
        text = path.read_text(encoding="utf-8")
        assert "fields/2" not in text, path
        assert "pitloom/2" not in text, path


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
        [("legacy-key", "key[1]"), ("legacy-key", "key[2]")],
        Claim(field="f", basis="declared"),
    ),
    "unknown-key": (
        {"Basis": "declared", "zzz": "x"},
        [("unknown-key", "key[0]"), ("unknown-key", "key[1]")],
        Claim(field="f"),
    ),
    "not-a-string": (
        {"basis": 3, "note": ["n"], "resolution": "r", "expansion": [1]},
        [
            ("value-not-string", "basis"),
            ("value-not-string", "note"),
            ("value-not-string", "resolution"),
            ("value-not-string", "expansion"),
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


def test_a_statement_reads_its_two_maps() -> None:
    record = claim_record(_FULL)
    parsed = parse_fields_statement_v2(
        _statement(
            fields={"b": record, "a": {"basis": "declared"}}, legacy={"c": _V1_ENTRY}
        )
    )
    assert not parsed.problems
    assert list(parsed.claims) == ["a", "b"]
    assert parsed.claims["b"] == ParsedClaim(
        claim=dataclasses.replace(_FULL, field="b")
    )
    assert parsed.claims["a"].claim == Claim(field="a", basis="declared")
    assert parsed.legacy == {"c": _V1_ENTRY}


def test_a_statement_with_one_map_has_no_problem() -> None:
    parsed = parse_fields_statement_v2(_statement(legacy={"c": _V1_ENTRY}))
    assert (parsed.problems, dict(parsed.claims)) == ((), {})


#: A version 2 statement that cannot be read whole, by what is wrong.
BAD_STATEMENTS: dict[str, object] = {
    "v1": {"schema": FIELDS_SCHEMA_V1, "kind": FIELDS_KIND, "fields": {}},
    "not-an-object": [FIELDS_SCHEMA_V2],
    "kind": {"schema": FIELDS_SCHEMA_V2, "legacy": {"c": _V1_ENTRY}},
    "maps": _statement(fields=[], legacy={}),
    "key-type": _statement(fields={1: {}, "a": {}}),
    "entries": _statement(fields={"a": "x", "b": {"evidence": "x"}}, legacy={"c": 1}),
    "both": _statement(fields={"a": {}}, legacy={"a": _V1_ENTRY}),
    "record-values": _statement(fields={"a": {"basis": 1}}),
}
_STATEMENT_PROBLEMS: dict[str, list[tuple[str, str]]] = {
    "v1": [("statement-schema-wrong", "")],
    "not-an-object": [("statement-schema-wrong", "")],
    "kind": [("statement-kind-wrong", "kind")],
    "maps": [("map-not-object", "fields"), ("map-empty", "legacy")],
    "key-type": [("key-not-string", "fields")],
    "entries": [
        ("entry-not-object", "fields[0]"),
        ("legacy-key", "fields[1].key[0]"),
        ("entry-not-object", "legacy[0]"),
    ],
    "both": [("key-in-both-maps", "fields[0]")],
    "record-values": [("value-not-string", "fields[0].basis")],
}


@pytest.mark.parametrize("name", sorted(BAD_STATEMENTS))
def test_a_bad_statement_is_reported_never_guessed(name: str) -> None:
    parsed = parse_fields_statement_v2(BAD_STATEMENTS[name])
    assert _codes(parsed.problems) == _STATEMENT_PROBLEMS[name]


def test_a_bad_entry_is_in_neither_map() -> None:
    parsed = parse_fields_statement_v2(BAD_STATEMENTS["entries"])
    assert list(parsed.claims) == ["b"]
    assert parsed.claims["b"].claim == Claim(field="b")
    assert not dict(parsed.legacy)
    both = parse_fields_statement_v2(BAD_STATEMENTS["both"])
    assert (dict(both.claims), dict(both.legacy)) == ({}, {})
    typed = parse_fields_statement_v2(BAD_STATEMENTS["key-type"])
    assert list(typed.claims) == ["a"]
