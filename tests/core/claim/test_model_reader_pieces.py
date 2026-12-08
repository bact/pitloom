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

import dataclasses

import pytest

from pitloom.core import claim as cm
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import PLAIN_FORM, LegacyForm, legacy_claim_entry
from pitloom.extract.ai_model._content_claims import (
    json_pointer,
    model_claim,
    record_key_claims,
)

_KEYS = ("general.author", "general.organization")


def _claim(location: str | tuple[str, ...] | None) -> cm.Claim:
    return model_claim("originators", "m.gguf", location)[0]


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
    """A tuple is a list in the record and the keys joined in the string
    (and in today's ``Field``); one string stays a string."""
    claim = _claim(location)
    assert cm.location_text(location) == text
    assert f"| Location: {text} |" in cm.claim_string(claim)
    assert cm.claim_record(claim)["location"] == record
    assert legacy_claim_entry(claim, PLAIN_FORM) == f"Source: m.gguf | Field: {text}"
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
        legacy_claim_entry(claim, PLAIN_FORM)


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
    """Registered, ``derived``, with no old word (taken, not ruled)."""
    entry = cm.TECHNIQUES_BY_NAME[cm.TECHNIQUE_FORMAT_SIGNATURE]
    assert (entry.method_class, entry.was) == ("derived", ())
    claim = cm.Claim(
        field="properties.format_detail",
        source=cm.SourceRef(label="m.pt", kind=cm.KIND_ARTIFACT_CONTENT),
        asserter=cm.SBOM_TOOL,
        method=cm.DERIVED,
        technique=cm.TECHNIQUE_FORMAT_SIGNATURE,
        basis=cm.MEASURED,
    )
    assert not cm.claim_problems(claim)


def test_the_tool_incompatible_reason() -> None:
    """Ruled 2026-12-09: class not able, a reason of a failed source."""
    reason = cm.REASON_TOOL_INCOMPATIBLE
    assert reason == "tool-incompatible"
    assert cm.reason_class(reason) == "not-able"
    assert reason in cm.reasons_of_outcome(cm.OUTCOME_FAILED)
    assert reason not in cm.PROVISIONAL
    assert not cm.vocabulary_problems()


@pytest.mark.parametrize(
    ("variant", "method", "technique"),
    [("GGUF name", "parsed", "url-path"), ("GGUF location", "read", None)],
)
def test_the_hub_dataset_id_rows_of_the_gguf_route(
    variant: str, method: str, technique: str | None
) -> None:
    """The model file states the URL: kind ``artifact-content``."""
    rows = {r.variant: r for r in cm.legacy_lookup("method", "hub_dataset_id")}
    row = rows[variant]
    assert (row.method_class, row.technique) == (method, technique)
    assert row.source_kind == cm.KIND_ARTIFACT_CONTENT


def test_a_gguf_dataset_claim_fits_only_its_own_row() -> None:
    """A wiring slip (the name's ``url-path`` dropped) is refused although
    it would print the same string."""
    form = LegacyForm(method="hub_dataset_id")
    named = model_claim("name", "m.gguf", "general.dataset.0.repo_url")[0]
    picked = dataclasses.replace(
        named, method=cm.PARSED, technique=cm.TECHNIQUE_URL_PATH
    )
    entry = (
        "Source: m.gguf | Field: general.dataset.0.repo_url | Method: hub_dataset_id"
    )
    assert legacy_claim_entry(picked, form) == entry
    wrong = dataclasses.replace(named, method=cm.PARSED)
    with pytest.raises(InternalError, match="fit no legacy method"):
        legacy_claim_entry(wrong, form)


@pytest.mark.parametrize(
    ("parts", "pointer"),
    [(("__metadata__", "a.b"), "/__metadata__/a.b"), (("x/y~z",), "/x~1y~0z")],
)
def test_a_json_pointer(parts: tuple[str, ...], pointer: str) -> None:
    assert json_pointer(*parts) == pointer


def test_the_key_claims_are_today_s_map_entries_in_sorted_order() -> None:
    """The claim form of ``record_dict_field_provenance``: sorted by key,
    each its own claim, ``Field`` the text given."""
    provenance: dict[str, str] = {}
    record_key_claims(
        provenance, "properties", ["b", "a"], "m.x", location="/{}".format
    )
    record_key_claims(
        provenance, "hyper", ["k"], "m.x", location="/{}".format, text="t.{}".format
    )
    assert provenance == {
        "properties.a": "Source: m.x | Field: /a",
        "properties.b": "Source: m.x | Field: /b",
        "hyper.k": "Source: m.x | Field: t.k",
    }
    assert list(provenance)[:2] == ["properties.a", "properties.b"]
