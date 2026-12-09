# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim builders of the Hugging Face Hub route and their printer:
today's string from each kind of claim, a slip in the wiring refused
though the string would be the same, and the parts of the two tables.

See also: test_hub_route_claims.py (each site through the real reader).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import dataclasses

import pytest

from pitloom.core import claim as cm
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import LegacyForm, LegacySource, legacy_claim_entry
from pitloom.extract.remote._hub_claims import (
    api_claim,
    card_claim,
    file_claim,
    hub_entry,
    joint_entry,
    name_claim,
    owner_entry,
    tag_claim,
)
from pitloom.extract.remote._hub_part_claims import (
    extra_data_claims,
    extra_lists_claims,
)
from pitloom.extract.remote.huggingface_field import (
    _extract_datasets,
    _extract_description,
    _parse_info_tags,
)

_REPO = "https://huggingface.co/o/m"
_OWNER = api_claim("creator", "#/author", cm.OTHER_PARTY)
_OLD_OWNER = (
    "Source: Hugging Face Hub | Field: model_info author | Method: repository_owner"
)


@pytest.mark.parametrize(
    "claim",
    [
        api_claim("version", "#/sha", cm.ORIGINATOR, rule=cm.RULE_DEFAULT_BRANCH),
        tag_claim("doi", "#/tags/0"),
        tag_claim("datasets", "#/tags", note="prefix dataset:"),
        card_claim("description", None, _REPO, parsed=True),
        card_claim("domain", "#/pipeline_tag", _REPO),
        file_claim("architecture", "config.json", "#/architectures/0", _REPO),
        name_claim("name", True),
        name_claim("name", False),
    ],
    ids=["api", "tag", "tag-list", "card-body", "card-key", "file", "hub", "typed"],
)
def test_every_kind_of_claim_prints_the_one_label_and_the_old_field(
    claim: cm.Claim,
) -> None:
    """Whatever the claim's own label, location and container, today's
    entry is the Hub's one label and the ``Field`` text given: a ``|`` in
    it cannot add a segment."""
    assert not cm.claim_problems(claim)
    assert hub_entry(claim, "x (y)") == "Source: Hugging Face Hub | Field: x (y)"
    assert hub_entry(claim, "a | Method: b") == (
        "Source: Hugging Face Hub | Field: a / Method: b"
    )


def _as_owner(claim: cm.Claim) -> str:
    """*claim* printed as the owner's entry is."""
    form = LegacyForm(
        method="repository_owner",
        field="model_info author",
        source=LegacySource("Hugging Face Hub"),
    )
    return legacy_claim_entry(claim, form)


def test_the_owner_entry_is_checked_against_its_legacy_row() -> None:
    assert owner_entry("creator", "model_info author") == _OLD_OWNER
    assert _as_owner(_OWNER) == _OLD_OWNER


@pytest.mark.parametrize(
    "slip",
    [
        dataclasses.replace(_OWNER, asserter=cm.ORIGINATOR),
        dataclasses.replace(_OWNER, asserter=cm.OTHER_PARTY, basis=cm.DETECTED),
        dataclasses.replace(_OWNER, method=cm.PARSED),
        card_claim("creator", "#/author", _REPO),
        dataclasses.replace(_OWNER, rule="newest"),
    ],
    ids=["asserter", "basis", "class", "kind", "rule"],
)
def test_a_wiring_slip_is_refused_though_the_string_is_the_same(
    slip: cm.Claim,
) -> None:
    """A claim wired with the wrong asserter, basis, class or kind of source
    would print the very same entry; the printer refuses it, as it does a
    rule that is not registered."""
    with pytest.raises(InternalError, match="legacy|breaks"):
        _as_owner(slip)


def test_a_table_prints_one_entry_and_checks_every_part() -> None:
    parts = [_OWNER, tag_claim("doi", "#/tags/0")]
    assert joint_entry(parts, "a / b") == "Source: Hugging Face Hub | Field: a / b"
    broken = dataclasses.replace(_OWNER, rule="newest")
    with pytest.raises(InternalError, match="breaks"):
        joint_entry([_OWNER, broken], "a / b")


def test_a_table_with_no_part_is_a_programming_error() -> None:
    """No part, no entry to print: the caller's slip, never an
    ``IndexError``."""
    with pytest.raises(InternalError, match="no part"):
        joint_entry([], "a / b")


def test_a_part_with_no_source_of_its_own_has_no_claim() -> None:
    """``hf.url`` is composed and the licence parts are the licence's: no
    claim here; a part that repeats a field takes that field's claim under
    its own name; a list this route does not write has none."""
    shared = {"hf.doi": tag_claim("doi", "#/tags/3")}
    keys = ["hf.url", "hf.license_raw", "hf.license_name", "hf.doi", "hf.sha"]
    found = extra_data_claims(keys, shared, _REPO)
    assert found[0] == dataclasses.replace(shared["hf.doi"], field="extra_data.hf.doi")
    assert [(c.field, c.rule) for c in found] == [
        ("extra_data.hf.doi", None),
        ("extra_data.hf.sha", "default-branch"),
    ]
    assert [c.field for c in extra_lists_claims(["hf.other", "hf.tags"], _REPO)] == [
        "extra_lists.hf.tags"
    ]


def test_a_tag_is_located_by_its_place_in_the_list() -> None:
    """The relation kept is the first known one, the DOI the last tag: each
    with the place of the tag it came from; a later empty DOI tag leaves
    no value."""
    tags = ["doi:10.1/a", "base_model:x:o/m", "base_model:merge:o/m", "doi:10.2/b"]
    found = _parse_info_tags(tags)
    assert (found.base_model_relation, found.relation_at) == ("merge", 2)
    assert (found.doi_val, found.doi_at) == ("10.2/b", 3)
    assert _parse_info_tags([*tags, "doi: "]).doi_val is None
    assert _parse_info_tags([]).relation_at is None


def test_the_card_claims_of_the_two_readers_name_the_repository(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The description and the datasets of a card: today's entry does not
    show the repository's page, which the claim carries as its container."""
    seen: list[cm.Claim] = []
    real = hub_entry

    def spy(claim: cm.Claim, field: str) -> str:
        seen.append(claim)
        return real(claim, field)

    monkeypatch.setattr("pitloom.extract.remote.huggingface_field.hub_entry", spy)
    provenance: dict[str, str] = {}
    data = {"card_text": "---\n---\n\nA model.", "card_data": {"datasets": ["o/d"]}}
    _extract_description(data, provenance, repository=_REPO)
    _extract_datasets(data, [], provenance, "m", repository=_REPO)
    assert provenance == {
        "description": "Source: Hugging Face Hub | Field: model card",
        "datasets": "Source: Hugging Face Hub | Field: model card YAML (datasets)",
    }
    containers = [c.source.container for c in seen if c.source is not None]
    assert containers == [_REPO, _REPO]
