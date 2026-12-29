# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The shared pieces of wiring step 3 (PR 3.0): a location of several
keys, the technique ``format-signature``, the reason
``tool-incompatible``, the GGUF rows of ``hub_dataset_id`` and the model
reader's claim helpers.

See also: tests/extract/ai_model/test_model_reader_claims.py (the
readers' claims).
"""

from __future__ import annotations

import pytest

from pitloom.core import claim as cm
from pitloom.core.claim import technique_names
from pitloom.core.claim_entry import claim_entry
from pitloom.core.field_origin import json_pointer
from pitloom.core.internal_error import InternalError
from pitloom.extract.ai_model._content_claims import (
    model_claim,
    record_key_claims,
)

_KEYS = ("general.author", "general.organization")


def _claim(location: str | tuple[str, ...] | None) -> cm.Claim:
    return model_claim("originators", "m.gguf", location)


@pytest.mark.parametrize(
    ("location", "text", "record"),
    [
        (_KEYS, "general.author, general.organization", list(_KEYS)),
        ("a, b", "a, b", "a, b"),
    ],
    ids=["several", "one-string"],
)
def test_a_location_of_several_keys(
    location: str | tuple[str, ...], text: str, record: str | list[str]
) -> None:
    """A tuple is a list in the record and the keys joined in the string;
    one string stays a string."""
    claim = _claim(location)
    assert cm.location_text(location) == text
    assert f"| Location: {text} |" in cm.claim_string(claim)
    assert cm.claim_record(claim)["location"] == record
    back = cm.parse_claim_record(cm.claim_record(claim), field=claim.field)
    assert back.claim == claim and not back.problems


def test_no_location_writes_none() -> None:
    assert cm.location_text(None) is None
    assert "location" not in cm.claim_record(_claim(None))


@pytest.mark.parametrize("location", [(), ("one",)], ids=["empty", "one-key"])
def test_a_tuple_of_fewer_than_two_keys_is_refused(
    location: tuple[str, ...],
) -> None:
    """One key is a string, none is ``None``: no printer writes the
    ``Field: `` an empty tuple would give."""
    claim = _claim(location)
    assert [p.code for p in cm.claim_problems(claim)] == ["location-not-several"]
    with pytest.raises(InternalError, match="location-not-several"):
        claim_entry(claim)


@pytest.mark.parametrize(
    ("value", "location", "problems"),
    [
        (["a", 1], None, ("value-not-string",)),
        ([1], None, ("value-not-string",)),
        ([["a"]], None, ("value-not-string",)),
        (["a", None], None, ("value-not-string",)),
        ({"a": "b"}, None, ("value-not-string",)),
        ([], None, ("value-not-in-list",)),
        (7, None, ("value-not-string",)),
    ],
    ids=["not-strings", "number-item", "nested", "null-item", "object"]
    + ["empty-list", "number"],
)
def test_a_record_location_that_is_no_list_of_strings_reads_as_none(
    value: object, location: str | None, problems: tuple[str, ...]
) -> None:
    record = {"source": "m.gguf", "location": value}
    parsed = cm.parse_claim_record(record, field="f")
    assert parsed.claim.source == cm.SourceRef(label="m.gguf", location=location)
    assert tuple(p.code for p in parsed.problems) == problems


def test_a_fields_statement_reads_a_location_list() -> None:
    claim = _claim(_KEYS)
    statement = {
        "schema": cm.FIELDS_SCHEMA_V2,
        "kind": cm.FIELDS_KIND,
        "field": {"originators": cm.claim_record(claim)},
    }
    parsed = cm.parse_fields_statement_v2(statement)
    assert not parsed.problems
    assert parsed.claims["originators"].claim == claim


def test_the_format_signature_technique() -> None:
    """Registered, ``derived`` (final)."""
    entry = cm.TECHNIQUES_BY_NAME[cm.TECHNIQUE_FORMAT_SIGNATURE]
    assert entry.method_class == "derived"
    claim = cm.Claim(
        field="properties.format_detail",
        source=cm.SourceRef(label="m.pt", kind=cm.KIND_ARTIFACT_CONTENT),
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=cm.TECHNIQUE_FORMAT_SIGNATURE,
        basis=cm.MEASURED,
    )
    assert not cm.claim_problems(claim)


def test_the_identifier_composition_technique() -> None:
    """Registered, ``synthesized`` (step 6 Q-a; step 3 Q-d).
    The ruled entry of a dataset page built from a Hub id, ``Written``
    with no change step, is refused by R13 today: why the GGUF route
    keeps its older entry (reported to the owner)."""
    name = technique_names.TECHNIQUE_IDENTIFIER_COMPOSITION
    entry = cm.TECHNIQUES_BY_NAME[name]
    assert (name, entry.method_class) == ("identifier-composition", "synthesized")
    claim = cm.Claim(
        field="download_url",
        source=cm.SourceRef(
            label="m.gguf", kind=cm.KIND_ARTIFACT_CONTENT, location="k"
        ),
        asserter=cm.SBOM_TOOL,
        method=cm.SYNTHESIZED,
        technique=name,
        basis=cm.INFERRED,
        change=cm.ChangeSteps(written="squad"),
    )
    assert [p.code for p in cm.claim_problems(claim)] == ["written-form-only"]


def test_the_tool_incompatible_reason() -> None:
    """Ruled 2026-12-09: class not able, a reason of a failed source."""
    reason = cm.REASON_TOOL_INCOMPATIBLE
    assert reason == "tool-incompatible"
    assert cm.reason_class(reason) == "unable"
    assert reason in cm.reasons_of_outcome(cm.OUTCOME_FAILED)
    assert reason not in cm.PROVISIONAL
    assert not cm.vocabulary_problems()


@pytest.mark.parametrize(
    ("parts", "pointer"),
    [(("__metadata__", "a.b"), "/__metadata__/a.b"), (("x/y~z",), "/x~1y~0z")],
)
def test_a_json_pointer(parts: tuple[str, ...], pointer: str) -> None:
    assert json_pointer(*parts) == pointer


def test_the_key_claims_are_claims_in_sorted_order() -> None:
    """Sorted by key, each its own claim, at the location given."""
    provenance: dict[str, str] = {}
    record_key_claims(
        provenance, "properties", ["b", "a"], "m.x", location="/{}".format
    )
    tail = " | Asserter: originator | Basis: declared"
    assert provenance == {
        f"properties.{key}": f"Source: m.x | Kind: artifact-content"
        f" | Location: /{key}{tail}"
        for key in ("a", "b")
    }
    assert all(isinstance(entry, cm.ClaimText) for entry in provenance.values())
    assert list(provenance) == ["properties.a", "properties.b"]
