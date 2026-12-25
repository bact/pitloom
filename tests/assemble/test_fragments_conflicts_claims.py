# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Whose claim a candidate of a merge's conflict record is: the document's
own, in either form, when it has one that is whole and of its value; else
none is made up.

See also: ``test_fragments_conflicts.py``.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pitloom.core import claim as cm
from tests._merge_conflicts import (
    ELEMENT,
    Merged,
    annotation,
    claim_line,
    claims_statement,
    document,
    element,
    merge,
)

pytestmark = pytest.mark.platform  # paths and files

_RECORD = {
    "asserter": "other-party",
    "basis": "declared",
    "kind": "registry",
    "location": "info.version",
    "source": "PyPI",
}
_TEXT = (
    "Source: PyPI | Kind: registry | Location: info.version"
    " | Asserter: other-party | Basis: declared"
)
_CLAIM = cm.Claim(
    field="version",
    source=cm.SourceRef(label="PyPI", kind=cm.KIND_REGISTRY, location="info.version"),
    asserter=cm.OTHER_PARTY,
    basis=cm.DECLARED,
)


def _document(
    version: str, comment: str | None = None, statement: str | None = None
) -> list[dict[str, Any]]:
    fields: dict[str, Any] = {"software_packageVersion": version}
    if comment is not None:
        fields["comment"] = comment
    notes = [] if statement is None else [annotation(statement, f"N{version}")]
    return [element(**fields), *notes]


def _claims(merged: Merged) -> list[cm.Claim]:
    """The claim of each candidate, less its value."""
    record = merged.records[ELEMENT, "version"]
    return [replace(one.claim, value=None) for one in record.candidates]


def _of(name: str) -> cm.Claim:
    """The claim of a value nobody is known to state, read from *name*."""
    source = cm.SourceRef(label=name, kind=cm.KIND_FRAGMENT)
    return cm.Claim(field="version", source=source)


@pytest.mark.parametrize("side", ["document", "first", "second", "filled"])
@pytest.mark.parametrize(
    ("comment", "statement"),
    [
        (f"Note.\n{claim_line('version', _TEXT)}", None),
        (None, claims_statement(version=_RECORD)),
        # One claim said in both forms is one.
        (claim_line("version", _TEXT), claims_statement(version=_RECORD)),
        (claim_line("version", f"{_TEXT} | Value: 1"), None),
        (claim_line("name", _TEXT) + f"; version: {_TEXT}", None),
    ],
    ids=["comment", "annotation", "both", "with-value", "second-entry"],
)
def test_a_side_that_claims_its_value_is_quoted(
    tmp_path: Path, side: str, comment: str | None, statement: str | None
) -> None:
    mine = _document("1", comment, statement)
    other = _document("2")
    if side == "document":
        merged = merge(tmp_path, document("m", mine), [("f.json", other)])
        expected = [_CLAIM, _of("f.json")]
    elif side == "first":
        fragments = [("d/e.json", mine), ("f.json", other)]
        merged = merge(tmp_path, document("m"), fragments)
        expected = [_CLAIM, _of("f.json")]
    elif side == "second":
        merged = merge(tmp_path, document("m", other), [("f.json", mine)])
        expected = [cm.Claim(field="version"), _CLAIM]
    else:  # the document has the element, and the fragment gives the value
        fragments = [("e.json", mine), ("f.json", other)]
        merged = merge(tmp_path, document("m", [element()]), fragments)
        expected = [_CLAIM, _of("f.json")]
    assert _claims(merged) == expected


_OTHER = _TEXT.replace("PyPI", "conda")


@pytest.mark.parametrize(
    ("comment", "statement"),
    [
        ("Metadata provenance: version: Source: PyPI | Location: info.version", None),
        (claim_line("version", "Source: PyPI | Kind: registry"), None),
        (claim_line("version", "Kind: registry | Kind: manifest"), None),
        (claim_line("version", f"{_TEXT} | Colour: red"), None),
        (claim_line("version", f"{_TEXT} | Value: 3"), None),
        (claim_line("description", _TEXT), None),
        (claim_line("version", _TEXT), claims_statement(name=_RECORD, version={})),
        (None, '{"kind":"other"}'),
        # Two claims: which one is of the value kept is not known.
        (claim_line("version", f"{_TEXT}; version: {_OTHER}"), None),
    ],
    ids=[
        "old-form",
        "partial",
        "unreadable",
        "unknown-key",
        "other-value",
        "other-field",
        "empty-record",
        "no-fields",
        "two",
    ],
)
def test_a_side_with_no_whole_claim_of_its_value_has_none(
    tmp_path: Path, comment: str | None, statement: str | None
) -> None:
    base = document("m", _document("2"))
    fragments = [("f.json", _document("1", comment, statement))]
    found = _claims(merge(tmp_path, base, fragments))
    assert found == [cm.Claim(field="version"), _of("f.json")]


def test_a_claim_of_a_fragment_folded_before_is_not_the_document_s(
    tmp_path: Path,
) -> None:
    """The element's comment holds each document's lines by then: a value is
    of the document that gave it alone."""
    base = document("m", _document("1"))
    fragments = [
        ("a.json", _document("1", claim_line("version", _TEXT))),
        ("b.json", _document("2")),
    ]
    merged = merge(tmp_path, base, fragments)
    assert _claims(merged) == [cm.Claim(field="version"), _of("b.json")]


def test_a_value_that_stands_in_for_one_is_no_candidate(tmp_path: Path) -> None:
    """A stand-in's mark says no source states the value."""
    technique = min(cm.STAND_IN_TECHNIQUES)
    statement = claims_statement(description=_RECORD)
    marked = statement[:-1] + f',"{cm.STAND_IN_MAP}":{{"version":"{technique}"}}}}'
    fragments = [
        ("a.json", _document("1", None, marked)),
        ("b.json", _document("2")),
        ("c.json", _document("3")),
    ]
    assert not merge(tmp_path / "1", document("m"), fragments[:2]).records
    merged = merge(tmp_path / "2", document("m"), fragments)
    assert _claims(merged) == [_of("b.json"), _of("c.json")]
    assert not merged.records[ELEMENT, "version"].rules


def test_a_model_s_names_have_a_record(tmp_path: Path) -> None:
    """A base model's name is settled after the last fragment: two fragments
    that agree on another replace it, with no conflict; two that do not are
    passed over."""

    def model(name: str) -> list[dict[str, Any]]:
        comment = claim_line("name", _TEXT) if name == "x" else "n"
        return [{**element("ai_AIPackage", comment=comment), "name": name}]

    def merged_with(*names: str) -> Merged:
        fragments = [(f"{n}-{name}.json", model(name)) for n, name in enumerate(names)]
        return merge(tmp_path, document("m", model("m")), fragments)

    assert not merged_with("x", "x").records
    merged = merged_with("y", "x", "y")
    assert merged.elements[ELEMENT]["name"] == "m"
    record = merged.records[ELEMENT, "name"]
    assert [
        (c.claim.value, c.fragment, c.claim.asserter) for c in record.candidates
    ] == [
        ("m", None, None),
        ("x", "1-x.json", cm.OTHER_PARTY),
        ("y", "0-y.json", None),
    ]


def test_a_generated_value_a_fragment_replaced_is_the_fragment_s(
    tmp_path: Path,
) -> None:
    """The document's description was made by Pitloom: the first fragment's
    replaces it, with no conflict, and the second is passed over for it."""
    made = {
        "asserter": "sbom-tool",
        "basis": cm.INFERRED,
        "kind": cm.KIND_ARTIFACT_CONTENT,
        "method": cm.SYNTHESIZED,
        "source": "m",
        "technique": "label-summary",
    }

    def model(text: str) -> list[dict[str, Any]]:
        return [element("ai_AIPackage", description=text)]

    held = [*model("made"), annotation(claims_statement(description=made))]
    fragments = [("a.json", model("one")), ("b.json", model("two"))]
    merged = merge(tmp_path, document("m", held), fragments)
    assert merged.elements[ELEMENT]["description"] == "one"
    record = merged.records[ELEMENT, "description"]
    assert [(c.claim.value, c.fragment) for c in record.candidates] == [
        ("one", "a.json"),
        ("two", "b.json"),
    ]


def test_an_entry_that_is_no_claim_gives_the_candidate_none(tmp_path: Path) -> None:
    """One of an earlier form, which this version keeps under ``legacy``."""
    entry = {"legacy": {"version": {"source": "PyPI", "method": "parsed"}}}
    statement = json.dumps(
        {**entry, "field": {}, "kind": "fields", "schema": cm.FIELDS_SCHEMA_V2}
    )
    fragments = [("a.json", _document("2", statement=statement))]
    merged = merge(tmp_path, document("m", _document("1")), fragments)
    claim = merged.records[ELEMENT, "version"].candidates[1].claim
    assert (claim.asserter, claim.source and claim.source.label) == (None, "a.json")


@pytest.mark.parametrize(
    ("pyname", "label", "field"),
    [
        ("software_homePage", "Homepage", "home_page_url"),
        ("software_downloadLocation", "Source", "download_url"),
    ],
    ids=["home-page", "download"],
)
def test_a_project_s_url_is_of_nobody_unless_claimed_by_the_field_s_name(
    tmp_path: Path, pyname: str, label: str, field: str
) -> None:
    """A project's URL has its entry under ``project_url.<label>``, which the
    record of the property does not read; one under the field's name it does."""
    names = (f"project_url.{label}", field)
    fragments = [
        (
            f"{n}.json",
            [element(**{pyname: f"https://h/{n}", "comment": claim_line(name, _TEXT)})],
        )
        for n, name in enumerate(names)
    ]
    merged = merge(tmp_path, document("m"), fragments)
    ((key, record),) = merged.records.items()
    assert key == (ELEMENT, field)
    asserters = [one.claim.asserter for one in record.candidates]
    assert asserters == [None, cm.OTHER_PARTY]
