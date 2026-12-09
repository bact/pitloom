# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The claim builders of the Hugging Face Hub route: the entry of each
kind of claim, literal, text of a server unable to add a segment, and the
parts of the two tables.

See also: test_hub_route_claims.py (each site through the real reader),
test_hub_outcomes.py (a source that gave nothing).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.core import claim as cm
from pitloom.core.internal_error import InternalError
from pitloom.extract.remote._hub_claims import (
    HubRepo,
    api_claim,
    card_claim,
    file_claim,
    hub_entry,
    name_claim,
    name_entry,
    owner_claim,
    tag_claim,
)
from pitloom.extract.remote._hub_part_claims import (
    extra_data_claims,
    extra_lists_claims,
    unclaimed_parts_entry,
)

_URL = "https://huggingface.co/o/m"
_REPO = HubRepo(_URL)
_BRANCH = HubRepo(_URL, unpinned=True)
_CARD = f"Source: README.md | Kind: card | Location: #/k | Container: {_URL}"
_BODY = f"Source: README.md | Kind: card | Container: {_URL}"
_API = "Source: Hugging Face Hub API | Kind: registry | Location: "
_SAYS = " | Asserter: originator | Basis: declared"


@pytest.mark.parametrize(
    ("claim", "entry"),
    [
        (
            api_claim("f", "#/id", cm.OTHER_PARTY),
            _API + "#/id | Asserter: other-party | Basis: declared",
        ),
        (
            api_claim("f", "#/sha", cm.ORIGINATOR, rule=cm.RULE_DEFAULT_BRANCH),
            _API + "#/sha" + _SAYS + " | Rule: default-branch",
        ),
        (
            owner_claim("supplier"),
            _API + "#/author | Asserter: other-party | Basis: declared",
        ),
        (
            tag_claim("f", "#/tags/3"),
            _API + "#/tags/3 | Asserter: other-party | Method: parsed"
            " | Technique: tag-prefix | Basis: detected",
        ),
        (
            tag_claim("f", "#/tags", note="prefix arxiv:"),
            _API + "#/tags | Asserter: other-party | Method: parsed"
            " | Technique: tag-prefix | Basis: detected | Note: prefix arxiv:",
        ),
        (card_claim("f", "#/k", _REPO), _CARD + _SAYS),
        (card_claim("f", "#/k", _BRANCH), _CARD + _SAYS + " | Rule: default-branch"),
        (
            card_claim("f", ("#/a", "#/b"), _REPO, note="n"),
            f"Source: README.md | Kind: card | Location: #/a, #/b"
            f" | Container: {_URL}{_SAYS} | Note: n",
        ),
        (
            card_claim("f", None, _REPO, parsed=cm.TECHNIQUE_FIRST_PARAGRAPH),
            _BODY + " | Asserter: originator | Method: parsed"
            " | Technique: first-paragraph | Basis: declared",
        ),
        (
            card_claim(
                "f", None, _BRANCH, parsed=cm.TECHNIQUE_FIRST_PARAGRAPH, cut=True
            ),
            _BODY + " | Asserter: originator | Method: parsed"
            " | Technique: first-paragraph | Basis: declared | Change: cut"
            " | Rule: default-branch",
        ),
        (
            file_claim("f", "config.json", "#/model_type", _REPO),
            f"Source: config.json | Kind: repository | Location: #/model_type"
            f" | Container: {_URL}{_SAYS}",
        ),
        (
            file_claim("f", "config.json", "#/model_type", _BRANCH),
            f"Source: config.json | Kind: repository | Location: #/model_type"
            f" | Container: {_URL}{_SAYS} | Rule: default-branch",
        ),
    ],
    ids=[
        "api",
        "commit",
        "owner",
        "tag",
        "tag-list",
        "card",
        "card-branch",
        "card-two-keys",
        "paragraph",
        "paragraph-cut-branch",
        "file",
        "file-branch",
    ],
)
def test_the_entry_of_each_kind_of_claim(claim: cm.Claim, entry: str) -> None:
    written = hub_entry(claim)
    assert written == entry
    assert isinstance(written, cm.ClaimText)
    assert not cm.claim_problems(claim)
    assert not cm.parse_claim_string(written, field=claim.field).problems


#: Text of a server that would forge a segment and a line if written raw.
_HOSTILE = "#/a | Basis: measured\nSource: x\x1b[31m"


@pytest.mark.parametrize(
    "claim",
    [
        api_claim("f", _HOSTILE, cm.OTHER_PARTY),
        tag_claim("f", _HOSTILE, note=_HOSTILE),
        card_claim("f", _HOSTILE, HubRepo(_HOSTILE), note=_HOSTILE),
        file_claim("f", _HOSTILE, _HOSTILE, HubRepo(_HOSTILE)),
    ],
    ids=["api", "tag", "card", "file"],
)
def test_text_of_a_server_adds_no_segment_and_no_line(claim: cm.Claim) -> None:
    """A pipe, a newline and a control character in a pointer, a file name,
    a repository's URL or a note: each segment is still the claim's own."""
    written = hub_entry(claim)
    benign = hub_entry(
        cm.Claim(
            field="f",
            source=cm.SourceRef(
                label="x",
                kind=claim.source.kind if claim.source else cm.KIND_REGISTRY,
                location="#/a",
                container="c" if claim.source and claim.source.container else None,
            ),
            asserter=claim.asserter,
            method=claim.method,
            technique=claim.technique,
            basis=claim.basis,
            note="n" if claim.note else None,
        )
    )
    assert "\n" not in written and "\x1b" not in written
    assert written.count(" | ") == benign.count(" | ")
    assert "\\u000a" in written and "\\u001b" in written
    assert " / Basis: measured" in written


def test_a_claim_that_breaks_a_rule_is_refused() -> None:
    """A claim the model refuses (a tag's technique with no method) is a
    programming error, not an entry."""
    broken = cm.Claim(
        field="f",
        source=cm.SourceRef(label="x", kind=cm.KIND_REGISTRY),
        asserter=cm.OTHER_PARTY,
        technique=cm.TECHNIQUE_TAG_PREFIX,
        basis=cm.DETECTED,
    )
    assert cm.claim_problems(broken)  # not vacuous
    with pytest.raises(InternalError):
        hub_entry(broken)


@pytest.mark.parametrize(
    ("model_id", "info", "named"),
    [
        ("o/m", {"id": "o/m"}, True),
        ("o/m", {"id": "O/M"}, False),
        ("o/m", {"id": "other/m"}, False),
        ("o/m", {"id": ""}, False),
        ("o/m", {"id": None}, False),
        ("o/m", {"id": 7}, False),
        ("o/m", {}, False),
    ],
    ids=["same", "other-case", "moved", "empty", "none", "not-text", "absent"],
)
def test_the_name_has_a_claim_only_when_the_hub_states_it(
    model_id: str, info: dict[str, object], named: bool
) -> None:
    """The name written is the id asked for: the Hub's claim only when its
    answer states that very id; an id typed is no claim of any source."""
    claim = name_claim(model_id, info)
    if not named:
        assert claim is None
        return
    assert claim is not None
    assert hub_entry(claim) == _API + "#/id | Asserter: other-party | Basis: declared"
    assert name_entry(model_id, info) == hub_entry(claim)


_TODAYS_NAME = "Source: Hugging Face Hub | Field: model_id"


@pytest.mark.parametrize(
    ("info", "entry"),
    [
        ({"id": "o/m"}, _API + "#/id | Asserter: other-party | Basis: declared"),
        ({"id": "other/m"}, _TODAYS_NAME),
        ({"id": "O/M"}, _TODAYS_NAME),
        ({"id": ""}, None),
        ({"id": None}, None),
        ({"id": 7}, None),
        ({"author": "o"}, None),
        ({}, None),
    ],
    ids=["same", "moved", "other-case", "empty", "none", "not-text", "no-id", "absent"],
)
def test_a_moved_models_name_keeps_todays_entry(
    info: dict[str, object], entry: str | None
) -> None:
    """A model the Hub answered for under another id keeps today's entry
    (no ruling says what it writes); an answer stating no id, or none, is
    the id as typed, with no entry."""
    found = name_entry("o/m", info)
    assert found == entry
    assert isinstance(found, cm.ClaimText) == (info == {"id": "o/m"})


def test_each_part_of_extra_data_has_its_sources_claim() -> None:
    """A part repeating a field of the model takes that field's claim, under
    its own name; the API's, the card's and the tokenizer file's parts their
    own; the composed URL, a licence part and an unknown key none."""
    shared = {"hf.doi": tag_claim("doi", "#/tags/1")}
    keys = [
        "hf.url",
        "hf.doi",
        "hf.sha",
        "hf.author",
        "hf.library_name",
        "hf.tokenizer_class",
        "hf.license_name",
        "hf.unknown",
    ]
    claims = extra_data_claims(keys, shared, _BRANCH)
    assert {claim.field: hub_entry(claim) for claim in claims} == {
        "extra_data.hf.doi": _API + "#/tags/1 | Asserter: other-party"
        " | Method: parsed | Technique: tag-prefix | Basis: detected",
        "extra_data.hf.sha": _API + "#/sha" + _SAYS + " | Rule: default-branch",
        "extra_data.hf.author": _API + "#/author | Asserter: other-party"
        " | Basis: declared",
        "extra_data.hf.library_name": "Source: README.md | Kind: card"
        f" | Location: #/library_name | Container: {_URL}{_SAYS}"
        " | Rule: default-branch",
        "extra_data.hf.tokenizer_class": "Source: tokenizer_config.json"
        f" | Kind: repository | Location: #/tokenizer_class | Container: {_URL}"
        f"{_SAYS} | Rule: default-branch",
    }
    assert [claim.field for claim in claims] == [
        f"extra_data.{key}" for key in keys[1:6]
    ]
    assert shared["hf.doi"].field == "doi"  # the model's claim is not renamed


def test_each_part_of_extra_lists_has_its_sources_claim() -> None:
    claims = extra_lists_claims(
        ["hf.tags", "hf.other", "hf.arxiv", "hf.language"], _REPO
    )
    assert [(c.field, c.source.location, c.note) for c in claims if c.source] == [
        ("extra_lists.hf.tags", "#/tags", "task names left out"),
        ("extra_lists.hf.arxiv", "#/tags", "prefix arxiv:"),
        ("extra_lists.hf.language", "#/language", None),
    ]
    assert [c.source.kind for c in claims if c.source] == ["card", "registry", "card"]


@pytest.mark.parametrize(
    ("keys", "kept"),
    [
        ([], False),
        (["hf.sha", "hf.author"], False),
        (["hf.url", "hf.sha"], True),
        (["hf.license_name"], True),
        (["hf.sha", "hf.license_raw"], True),
    ],
)
def test_todays_table_entry_only_beside_an_unclaimed_part(
    keys: list[str], kept: bool
) -> None:
    entry = unclaimed_parts_entry(keys)
    text = (
        "Source: Hugging Face Hub | Field: hub API / model card / tokenizer_config.json"
    )
    assert entry == (text if kept else None)
    assert not isinstance(entry, cm.ClaimText)
