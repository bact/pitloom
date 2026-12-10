# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim-model parts project metadata needs: a location of several
keys, an entry that keeps its claims (one field, two files), a stand-in
mark, and the ``stand_in`` map and claim lists of a ``fields/2``
statement.

See also: ``tests/core/claim/test_fields.py`` (the statement reader),
``tests/core/test_legacy_entry.py`` (the printers).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim import entry as ce
from pitloom.core.internal_error import InternalError

_KEYS = ("metadata.author", "metadata.author_email")


def _claim(location: str | tuple[str, ...] | None) -> cm.Claim:
    return cm.Claim(
        field="author",
        source=cm.SourceRef(
            label="setup.cfg", kind=cm.KIND_MANIFEST, location=location
        ),
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )


def test_location_list_record_string_and_back() -> None:
    claim = _claim(_KEYS)
    assert cm.claim_record(claim)["location"] == list(_KEYS)
    assert "Location: metadata.author, metadata.author_email |" in cm.claim_string(
        claim
    )
    parsed = cm.parse_claim_record(cm.claim_record(claim), field="author")
    assert not parsed.problems
    assert parsed.claim == claim
    # the string is the short form: one text, never a list again
    text = cm.parse_claim_string(cm.claim_string(claim), field="author")
    assert text.claim.source is not None
    assert text.claim.source.location == "metadata.author, metadata.author_email"


def test_one_location_is_a_string() -> None:
    assert cm.claim_record(_claim("metadata.author"))["location"] == "metadata.author"


def test_a_location_list_of_one_key_is_refused_by_the_checks() -> None:
    """The record reader reads a list; rule R10 refuses fewer than two keys
    (a writer of project metadata writes one key as a string)."""
    record = {**cm.claim_record(_claim(None)), "location": ["metadata.author"]}
    parsed = cm.parse_claim_record(record, field="author")
    assert not parsed.problems
    codes = [p.code for p in cm.claim_problems(parsed.claim)]
    assert codes == ["location-not-several"]


def test_one_location_refuses_a_list() -> None:
    assert _claim("x").source is not None
    assert cm.SourceRef(label="a", location="x").one_location() == "x"
    with pytest.raises(InternalError, match="several keys"):
        cm.SourceRef(label="a", location=_KEYS).one_location()


def test_claim_entry_keeps_its_claims() -> None:
    first, second = _claim(_KEYS), _claim("author")
    entry = ce.ClaimEntry.of((first, second))
    assert isinstance(entry, cm.ClaimText)
    assert entry.claims == (first, second)
    assert entry == cm.claim_string(first) + "\n" + cm.claim_string(second)
    assert ce.entry_claims(entry) == (first, second)


def test_entry_claims_of_a_plain_claim_string() -> None:
    claim = _claim("metadata.author")
    assert ce.entry_claims(cm.claim_text(claim)) == (replace(claim, field=""),)
    assert ce.entry_claims(cm.ClaimText("Source: a | Nonsense: b")) is None


def test_stand_in_text() -> None:
    mark = ce.stand_in_text(
        cm.StandIn(field="name", technique=cm.STAND_IN_NAME, value="unknown")
    )
    assert isinstance(mark, ce.StandInText)
    assert mark == "stand-in-name"
    assert mark.technique == cm.STAND_IN_NAME


def _statement(**maps: Any) -> dict[str, Any]:
    return {"schema": cm.FIELDS_SCHEMA_V2, "kind": cm.FIELDS_KIND, **maps}


def test_statement_reads_stand_in_marks_and_claim_lists() -> None:
    record = cm.claim_record(_claim("author"))
    found = cm.parse_fields_statement_v2(
        _statement(
            field={"author": [record, record], "name": record},
            stand_in={"version": "stand-in-root"},
        )
    )
    assert not found.problems
    assert set(found.claims) == {"name"}
    assert [p.claim.field for p in found.claim_lists["author"]] == ["author"] * 2
    assert found.stand_ins == {"version": "stand-in-root"}


@pytest.mark.parametrize(
    ("maps", "code"),
    [
        ({"stand_in": {"name": "unknown"}}, "value-not-in-list"),
        ({"stand_in": {"name": 1}}, "value-not-in-list"),
        (
            {"stand_in": {"name": "stand-in-name"}, "legacy": {"name": {}}},
            "key-in-both-maps",
        ),
        ({"field": {"author": [{}]}}, "entry-not-object"),
        ({"field": {"author": [{}, 1]}}, "entry-not-object"),
    ],
    ids=["not-a-technique", "not-text", "two-maps", "list-of-one", "not-objects"],
)
def test_statement_refuses_a_bad_mark_or_list(maps: dict[str, Any], code: str) -> None:
    found = cm.parse_fields_statement_v2(_statement(**maps))
    assert code in [p.code for p in found.problems]
    assert not found.stand_ins
    assert not found.claim_lists


def test_new_techniques_are_registered_in_their_class() -> None:
    assert cm.technique_class(cm.TECHNIQUE_MODULE_DOCSTRING) == cm.PARSED
    assert cm.technique_class(cm.TECHNIQUE_CALL_KEYWORD) == cm.PARSED
    assert cm.technique_class(cm.TECHNIQUE_VCS_TAG) == cm.SYNTHESIZED
