# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for the sources that agree with a claim: the key ``Agrees`` of
its string, the list ``agrees`` of its record, both read back, and the
rules an entry must meet.

Nothing Pitloom writes sets :attr:`Claim.agrees` yet.

See also: :mod:`pitloom.core.claim._agrees`, ``test_string.py``,
``test_fields.py``, ``test_check.py``.
"""

from __future__ import annotations

import dataclasses
import json
from typing import Any

import pytest

from pitloom.core.claim import (
    FIELDS_KIND,
    FIELDS_SCHEMA_V2,
    Agreeing,
    Claim,
    SourceRef,
    claim_problems,
    claim_record,
    claim_string,
    parse_claim_record,
    parse_claim_string,
    parse_fields_statement_v2,
)
from pitloom.core.claim._agrees import (
    AGREES_VOCABULARIES,
    agrees_records,
    entry_values,
    parse_agrees,
)

#: The stated licence of the ruled example (tomli), with nothing agreeing.
_STATED = Claim(
    field="license",
    source=SourceRef(
        label="sdist PKG-INFO", kind="core-metadata", container="tomli-2.4.1.tar.gz"
    ),
    asserter="originator",
    basis="declared",
    value="MIT",
)
_STATED_STRING = (
    "Source: sdist PKG-INFO | Kind: core-metadata"
    " | Container: tomli-2.4.1.tar.gz | Asserter: originator"
    " | Basis: declared | Value: MIT"
)
_STATED_RECORD = {
    "asserter": "originator",
    "basis": "declared",
    "container": "tomli-2.4.1.tar.gz",
    "kind": "core-metadata",
    "source": "sdist PKG-INFO",
    "value": "MIT",
}
#: The matched licence file of the ruled example, as an entry.
_MATCH = Agreeing(
    source="LICENSE",
    kind="package-file",
    asserter="originator",
    basis="declared",
    method="matched",
    technique="license-text",
    tool="licenseid 0.10.1",
)
#: The ruled record of that entry (licences.md, "PR 7.3: the form").
_MATCH_RECORD = {
    "source": "LICENSE",
    "kind": "package-file",
    "asserter": "originator",
    "basis": "declared",
    "method": "matched",
    "technique": "license-text",
    "tool": "licenseid 0.10.1",
}
_PLAIN = Agreeing(
    source="CITATION.cff", kind="package-file", asserter="originator", basis="declared"
)


def _with(*agrees: Agreeing) -> Claim:
    return dataclasses.replace(_STATED, agrees=agrees)


def test_claim_with_nothing_agreeing_is_written_as_before() -> None:
    assert not _STATED.agrees
    assert claim_string(_STATED) == _STATED_STRING
    assert claim_record(_STATED) == _STATED_RECORD
    assert "agrees" not in claim_record(_STATED)
    assert parse_claim_string(_STATED_STRING, field="license").claim == _STATED


def test_ruled_example_string_and_record() -> None:
    claim = _with(_MATCH)
    assert claim_string(claim) == (
        "Source: sdist PKG-INFO | Kind: core-metadata"
        " | Container: tomli-2.4.1.tar.gz | Asserter: originator"
        " | Basis: declared | Agrees: LICENSE | Value: MIT"
    )
    record = claim_record(claim)
    assert record == {**_STATED_RECORD, "agrees": [_MATCH_RECORD]}
    assert list(record) == sorted(record)
    agrees = record["agrees"]
    assert isinstance(agrees, list)
    first = agrees[0]
    assert isinstance(first, dict)
    assert list(first) == sorted(_MATCH_RECORD)
    assert not claim_problems(claim)


@pytest.mark.parametrize(
    ("agrees", "text", "records"),
    [
        (
            (_PLAIN,),
            "Agrees: CITATION.cff",
            [
                {
                    "asserter": "originator",
                    "basis": "declared",
                    "kind": "package-file",
                    "source": "CITATION.cff",
                }
            ],
        ),
        (
            (Agreeing(source="LICENSE"), _PLAIN),
            "Agrees: LICENSE, CITATION.cff",
            [
                {"source": "LICENSE"},
                {
                    "asserter": "originator",
                    "basis": "declared",
                    "kind": "package-file",
                    "source": "CITATION.cff",
                },
            ],
        ),
        (
            (Agreeing(source="a|b.py"), Agreeing(source="a/b.py")),
            "Agrees: a\\u007cb.py, a/b.py",
            [{"source": "a|b.py"}, {"source": "a/b.py"}],
        ),
        ((Agreeing(source="a\nb"),), "Agrees: a\\u000ab", [{"source": "a\nb"}]),
        (
            (Agreeing(source="setup.py, setup.cfg"),),
            "Agrees: setup.py, setup.cfg",
            [{"source": "setup.py, setup.cfg"}],
        ),
        (
            (Agreeing(source="x", tool="t|u"),),
            "Agrees: x",
            [{"source": "x", "tool": "t|u"}],
        ),
    ],
    ids=["no-match", "two", "bar-and-slash", "newline", "comma", "facet-kept"],
)
def test_string_and_record_of_entries(
    agrees: tuple[Agreeing, ...], text: str, records: list[dict[str, str]]
) -> None:
    claim = _with(*agrees)
    assert f" | Basis: declared | {text} | Value: MIT" in claim_string(claim)
    assert claim_record(claim)["agrees"] == records
    assert json.loads(json.dumps(claim_record(claim)))["agrees"] == records


@pytest.mark.parametrize(
    "agrees",
    [(_MATCH,), (_PLAIN,), (_MATCH, _PLAIN), (Agreeing(source="a\nb, c\\d"),)],
    ids=["match", "plain", "two", "escapes"],
)
def test_record_round_trip(agrees: tuple[Agreeing, ...]) -> None:
    claim = _with(*agrees)
    parsed = parse_claim_record(claim_record(claim), field="license")
    assert not parsed.problems
    assert parsed.claim == claim
    statement = {
        "schema": FIELDS_SCHEMA_V2,
        "kind": FIELDS_KIND,
        "field": {"license": json.loads(json.dumps(claim_record(claim)))},
    }
    read = parse_fields_statement_v2(statement)
    assert not read.problems
    assert read.claims["license"].claim == claim


@pytest.mark.parametrize(
    ("agrees", "back"),
    [
        ((_MATCH,), (Agreeing(source="LICENSE"),)),
        ((_MATCH, _PLAIN), (Agreeing(source="LICENSE, CITATION.cff"),)),
        ((Agreeing(source="a\nb\\c"),), (Agreeing(source="a\nb\\c"),)),
        (
            (Agreeing(source="setup.py, setup.cfg"),),
            (Agreeing(source="setup.py, setup.cfg"),),
        ),
    ],
    ids=["labels-only", "several-stay-joined", "escapes", "comma"],
)
def test_string_gives_back_the_labels_alone(
    agrees: tuple[Agreeing, ...], back: tuple[Agreeing, ...]
) -> None:
    parsed = parse_claim_string(claim_string(_with(*agrees)), field="license")
    assert not parsed.problems
    assert parsed.claim == _with(*back)
    assert claim_string(parsed.claim) == claim_string(_with(*agrees))


def test_repeated_agrees_segment_keeps_the_first() -> None:
    parsed = parse_claim_string("Source: s | Agrees: a | Agrees: b", field="f")
    assert parsed.claim.agrees == (Agreeing(source="a"),)
    assert [(p.code, p.place) for p in parsed.problems] == [
        ("repeated-key", "segment[3]")
    ]


@pytest.mark.parametrize(
    ("value", "agrees", "problems"),
    [
        ("LICENSE", (), [("list-not-array", "agrees")]),
        (None, (), [("list-not-array", "agrees")]),
        ({"source": "LICENSE"}, (), [("list-not-array", "agrees")]),
        ([], (), [("list-empty", "agrees")]),
        (
            ["LICENSE", {"source": "b"}],
            (Agreeing(source="b"),),
            [("entry-not-object", "agrees[0]")],
        ),
        (
            [{"kind": "package-file"}, {"source": "b"}],
            (Agreeing(source="b"),),
            [("key-missing", "agrees[0].source")],
        ),
        ([{"source": 3}], (), [("value-not-string", "agrees[0].source")]),
        (
            [{"source": "a", "label": "x", 7: "y", "zone": "z"}],
            (Agreeing(source="a"),),
            [
                ("unknown-key", "agrees[0].key[0]"),
                ("unknown-key", "agrees[0].key[1]"),
                ("unknown-key", "agrees[0].key[3]"),
            ],
        ),
        (
            [{"source": "a", "tool": ["t"], "technique": None, "kind": 1}],
            (Agreeing(source="a"),),
            [
                ("value-not-string", "agrees[0].kind"),
                ("value-not-string", "agrees[0].technique"),
                ("value-not-string", "agrees[0].tool"),
            ],
        ),
        (
            [
                {
                    "source": "a",
                    "kind": "licence-file",
                    "asserter": "author",
                    "basis": "stated",
                    "method": "guessed",
                    "technique": "license-text",
                }
            ],
            (Agreeing(source="a", technique="license-text"),),
            [
                ("value-not-in-list", "agrees[0].kind"),
                ("value-not-in-list", "agrees[0].asserter"),
                ("value-not-in-list", "agrees[0].basis"),
                ("value-not-in-list", "agrees[0].method"),
            ],
        ),
    ],
    ids=[
        "string",
        "null",
        "object",
        "empty",
        "item-not-object",
        "no-source",
        "source-not-string",
        "unknown-keys",
        "not-strings",
        "outside-vocabulary",
    ],
)
def test_record_problems(
    value: Any, agrees: tuple[Agreeing, ...], problems: list[tuple[str, str]]
) -> None:
    parsed = parse_claim_record({"source": "s", "agrees": value}, field="license")
    assert parsed.claim.agrees == agrees
    assert [(p.code, p.place) for p in parsed.problems] == problems


def test_record_problem_place_inside_a_statement() -> None:
    statement = {
        "schema": FIELDS_SCHEMA_V2,
        "kind": FIELDS_KIND,
        "field": {"license": {"source": "s", "agrees": [{"source": "a", "x": "y"}]}},
    }
    read = parse_fields_statement_v2(statement)
    assert [(p.code, p.place) for p in read.problems] == [
        ("unknown-key", "field[0].agrees[0].key[1]")
    ]
    assert read.claims["license"].claim.agrees == (Agreeing(source="a"),)


@pytest.mark.parametrize(
    ("entry", "problems"),
    [
        (_MATCH, []),
        (_PLAIN, []),
        (Agreeing(source="LICENSE"), []),
        (Agreeing(source=""), [("source-missing", "R10", "agrees[1].source")]),
        (
            Agreeing(
                source="a",
                kind="licence-file",  # type: ignore[arg-type]
                asserter="author",  # type: ignore[arg-type]
                basis="stated",  # type: ignore[arg-type]
                method="guessed",  # type: ignore[arg-type]
            ),
            [
                ("value-not-in-list", "R1", "agrees[1].kind"),
                ("value-not-in-list", "R1", "agrees[1].asserter"),
                ("value-not-in-list", "R1", "agrees[1].basis"),
                ("value-not-in-list", "R1", "agrees[1].method"),
            ],
        ),
        (
            Agreeing(source="a", technique="License Text"),
            [("technique-not-kebab", "R1", "agrees[1].technique")],
        ),
    ],
    ids=["match", "plain", "label-only", "no-source", "vocabulary", "technique"],
)
def test_check_problems(entry: Agreeing, problems: list[tuple[str, str, str]]) -> None:
    found = claim_problems(_with(_PLAIN, entry))
    assert [(p.code, p.rule, p.place) for p in found] == problems


def test_an_entry_record_holds_exactly_the_fields_of_agreeing() -> None:
    """The keys an entry is written and read with are the fields of
    :class:`Agreeing`: a field added there is written and read back, not
    refused as an unknown key."""
    names = sorted(field.name for field in dataclasses.fields(Agreeing))
    values: dict[str, Any] = {
        name: AGREES_VOCABULARIES.get(name, ("x",))[0] for name in names
    }
    entry = Agreeing(**values)
    assert list(entry_values(entry)) == names
    found: list[Any] = []
    assert parse_agrees({"agrees": agrees_records((entry,))}, found) == (entry,)
    assert not found
