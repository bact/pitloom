# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A Model Provenance Kit match beside several declared base models: it
agrees with the claim of the base model it is, whichever that is; it is a
conflict only when it is none of them, the first declared value first; a
compare is run with the first that is a Hub id.

See also: :mod:`tests.enrich.provenance_kit.test_enricher` (one declared
base model) and :mod:`tests._kit_enrich` (the stand-in runner).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_caller import mark_read
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_model_key import hub_model_of
from pitloom.core.legacy_entry import claim_entry, claims_entry
from pitloom.enrich.provenance_kit import BASE_FIELD
from pitloom.enrich.provenance_kit._kit_bases import compared_base, declared_bases
from pitloom.enrich.provenance_kit._runner import RunResult
from tests._conflicts import base_candidates, statement_of
from tests._kit_enrich import compare_result as _compare
from tests._kit_enrich import enrich_with as _enrich
from tests._kit_enrich import kit_claims as _claims
from tests._kit_enrich import kit_model as _model
from tests._kit_enrich import said as _said
from tests._kit_enrich import scan_result as _scan

#: The claim of a base model the model file's header states.
_HEADER = cm.Claim(
    field=BASE_FIELD,
    source=cm.SourceRef(
        label="model.safetensors",
        kind=cm.KIND_ARTIFACT_CONTENT,
        location="general.base_model.0.repo_url",
    ),
    asserter=cm.ORIGINATOR,
    basis=cm.DECLARED,
)
#: The claim of a base model the card states second.
_CARD = cm.Claim(
    field=BASE_FIELD,
    source=cm.SourceRef(
        label="README.md", kind=cm.KIND_CARD, location="#/base_model/1"
    ),
    asserter=cm.ORIGINATOR,
    basis=cm.DECLARED,
)


_HUB = "https://huggingface.co"


def _agreeing(claim: cm.Claim) -> tuple[cm.Agreeing, ...]:
    assert claim.source is not None
    return (
        cm.Agreeing(
            source=claim.source.label,
            kind=claim.source.kind,
            asserter=claim.asserter,
            basis=claim.basis,
        ),
    )


def _two_bases(first: str, second: str) -> AiModelMetadata:
    """A model whose header states *first* and whose card adds *second*."""
    model = _model(first)
    model.base_models = [first, second]
    model.provenance[BASE_FIELD] = claims_entry(_HEADER, _CARD)
    return model


@pytest.mark.parametrize(
    ("first", "second", "agrees"),
    [
        # The match is the second base model: its claim, not the first's.
        ("acme/other", "openai-community/gpt2", _CARD),
        ("openai-community/gpt2", "acme/other", _HEADER),
        # A base it may be gives way to one it is.
        ("other/gpt2", "openai-community/gpt2", _CARD),
        # A base stated twice: the first claim of it.
        ("openai-community/gpt2", "openai-community/gpt2", _HEADER),
    ],
    ids=["second", "first", "undecided-then-same", "twice"],
)
def test_a_match_agrees_with_the_claim_of_the_base_it_is(
    first: str, second: str, agrees: cm.Claim
) -> None:
    model = _two_bases(first, second)
    _enrich(model, _scan())
    assert [c.agrees for c in _claims(model)] == [_agreeing(agrees)] * 2
    assert not model.weight_matches and not model.base_model_conflicts


@pytest.mark.parametrize(
    ("first", "second", "kept", "claim"),
    [
        ("acme/one", "acme/two", "acme/one", _HEADER),
        # The base a compare runs with: the first Hub model, not the first.
        ("datasets/o", "acme/two", "acme/two", _CARD),
        ("  ", "acme/two", "acme/two", _CARD),
    ],
    ids=["first", "first-hub-model", "blank-first"],
)
def test_a_match_that_is_none_of_them_is_a_conflict_with_the_compared_one(
    caplog: pytest.LogCaptureFixture,
    first: str,
    second: str,
    kept: str,
    claim: cm.Claim,
) -> None:
    model = _two_bases(first, second)
    _enrich(model, _scan())
    weights, _ = _claims(model)
    assert weights.agrees == () and model.weight_matches == ["gpt2"]
    assert base_candidates(model) == [
        {"value": kept, "asserter": "originator", "source": claim_entry(claim)},
        {"value": "gpt2", "asserter": "sbom-tool", "source": statement_of(weights)},
    ]
    ((_, code, line),) = _said(caplog)
    assert code == "base-model-conflict"
    assert f"declared base models; both kept, {kept} first" in line


def test_the_declared_base_model_is_held_as_its_entry_states_it() -> None:
    """With the release a GGUF entry states: two of one name are two."""
    model = _two_bases("acme/one", "acme/two")
    release = BaseDetail(False, version="2")
    model.base_model_details = {0: release}
    mark_read(model)
    _enrich(model, _scan())
    declared, matched = model.base_model_conflicts
    assert (declared.detail, matched.detail) == (release, None)


def test_a_base_it_may_be_is_named_and_no_conflict_is_held(
    caplog: pytest.LogCaptureFixture,
) -> None:
    model = _two_bases("acme/one", "other/gpt2")
    _enrich(model, _scan())
    assert model.weight_matches == ["gpt2"] and not model.base_model_conflicts
    assert [code for _, code, _ in _said(caplog)] == ["base-model-ambiguous"]
    assert "other/gpt2" in _said(caplog)[0][2]


def test_an_entry_that_keeps_no_claim_per_base_model_gives_no_agrees() -> None:
    """Two base models and one claim: which claim is whose cannot be told."""
    model = _two_bases("acme/other", "openai-community/gpt2")
    model.provenance[BASE_FIELD] = claims_entry(_CARD)
    mark_read(model)
    _enrich(model, _scan())
    assert [c.agrees for c in _claims(model)] == [()] * 2


@pytest.mark.parametrize(
    "second",
    ["openai-community/gpt2", "https://huggingface.co/openai-community/gpt2"],
    ids=["id", "url"],
)
def test_a_compare_agrees_with_the_claim_of_the_base_it_ran_with(second: str) -> None:
    """With several base models, ``Value`` says which one it confirms."""
    model = _two_bases("a plain name", second)
    _enrich(model, _compare("compare-finetune-confirmed.json", "openai-community/gpt2"))
    (claim,) = _claims(model)
    assert claim.agrees == _agreeing(_CARD)
    assert claim.value == "openai-community/gpt2"


@pytest.mark.parametrize(
    "second",
    ["https://huggingface.co/OpenAI-Community/GPT2", "  ", "ft"],
    ids=["other-spelling", "blank", "the-model-itself"],
)
def test_one_base_model_in_several_texts_is_one(second: str) -> None:
    """Another spelling, a blank text or the model's own name adds no base
    model: the compare claim names the one, by the id of the spelling its
    package is drawn from (a stated URL over the id it names), as the
    compare is run with."""
    model = _two_bases("openai-community/gpt2", second)
    _enrich(model, _compare("compare-finetune-confirmed.json", "openai-community/gpt2"))
    (claim,) = _claims(model)
    assert claim.value == hub_model_of(compared_base(model))
    assert str(claim.value).lower() == "openai-community/gpt2"


@pytest.mark.parametrize(
    ("bases", "declared"),
    [
        (
            ["org/a", " ORG/A ", "https://huggingface.co/org/a", "org/b"],
            ["https://huggingface.co/org/a", "org/b"],
        ),
        (["FT", "org/b", "  "], ["org/b"]),
        (["https://e.org/m?sid=a", "https://e.org/m?sid=b"], None),
    ],
    ids=["spellings", "own-and-blank", "possible-credential"],
)
def test_each_declared_base_model_is_listed_once(
    bases: list[str], declared: list[str] | None
) -> None:
    model = AiModelMetadata(name="ft", base_models=bases)
    assert declared_bases(model) == (bases if declared is None else declared)


def test_a_scan_match_of_one_of_several_names_the_one_it_agrees_with() -> None:
    """``Value`` is the declared Hub id the match agrees with, not the
    reference set's name of it."""
    model = _two_bases("acme/other", "openai-community/gpt2")
    _enrich(model, _scan())
    assert [c.value for c in _claims(model)] == ["openai-community/gpt2"] * 2


@pytest.mark.parametrize("bases", [["Gpt2", "acme/other"], ["gpt2"]])
def test_a_scan_match_of_a_display_name_is_undecided(bases: list[str]) -> None:
    """A GGUF display name names no Hub id: a match spelt alike may be it
    or not, so it agrees with none and is said as undecided."""
    model = _two_bases(*bases) if len(bases) == 2 else _model(bases[0])
    model.base_model_details = {0: BaseDetail(True)}
    _enrich(model, _scan())
    assert [(c.value, c.agrees) for c in _claims(model)] == [("gpt2", ())] * 2
    assert model.weight_matches == ["gpt2"] and not model.base_model_conflicts


def test_a_hub_url_base_is_the_model_its_id_names() -> None:
    """A scan match of the model a declared Hub URL names confirms it."""
    model = _two_bases("acme/other", "https://huggingface.co/openai-community/gpt2")
    _enrich(model, _scan())
    assert [c.agrees for c in _claims(model)] == [_agreeing(_CARD)] * 2
    assert not model.weight_matches and not model.base_model_conflicts


@pytest.mark.parametrize(
    ("bases", "extra", "expected"),
    [
        (["a plain name", " org/b ", "org/c"], {}, "org/b"),
        (["a plain name", f"{_HUB}/org/a", "org/b"], {}, f"{_HUB}/org/a"),
        (["datasets/x", "org/a"], {}, "org/a"),
        (["org/a@v1", "org/b"], {}, "org/b"),
        (["not a hub id", "  "], {}, "not a hub id"),
        (["  ", "not a hub id"], {}, "not a hub id"),
        (["  "], {}, ""),
        ([], {"hf.base_model": "org/part"}, ""),
        (None, {"hf.base_model": "org/part"}, "org/part"),
        (None, {"hf.base_model": 5}, ""),
    ],
    ids=[
        "first-hub-id",
        "hub-url",
        "dataset-id",
        "revision",
        "no-hub-id",
        "blank-last",
        "blank",
        "empty",
        "part",
        "part-no-text",
    ],
)
def test_the_compare_runs_with_the_first_hub_id(
    bases: list[str] | None, extra: dict[str, object], expected: str
) -> None:
    model = AiModelMetadata(name="ft", base_models=bases, extra_data=dict(extra))
    assert compared_base(model) == expected


@pytest.mark.parametrize(
    ("bases", "details", "declared", "compared"),
    [
        (["Gpt2", "org/b"], {0: BaseDetail(True)}, ["Gpt2", "org/b"], "org/b"),
        (["Gpt2", "org/b"], {}, ["Gpt2", "org/b"], "Gpt2"),
        (["Gpt2", "gpt2"], {0: BaseDetail(True)}, ["gpt2"], "gpt2"),
        (["Ft"], {0: BaseDetail(True)}, [], ""),
        (
            ["Gpt2", "gpt2", "https://e.org/x"],
            {0: BaseDetail(True, url="https://e.org/x")},
            ["Gpt2", "gpt2"],
            "gpt2",
        ),
    ],
    ids=["display-name", "card-id", "display-and-card", "own-name", "other-url"],
)
def test_a_display_name_is_never_compared_as_a_hub_id(
    bases: list[str],
    details: dict[int, BaseDetail],
    declared: list[str],
    compared: str,
) -> None:
    """A GGUF ``name`` names no Hub model: the compare runs with the
    first base that does; the card's id the name is written from is the
    same base model, listed once, by the id compared, unless the name
    states a URL of another page."""
    model = AiModelMetadata(name="ft", base_models=bases, base_model_details=details)
    assert declared_bases(model) == declared
    assert compared_base(model) == compared


def test_a_compare_agrees_with_a_base_stated_with_white_space() -> None:
    """The card's text is stripped before its claim is looked up: the
    compare with ``org/base`` agrees with the claim of `` org/base ``."""
    model = _model(" distilbert/distilgpt2 ")
    _enrich(model, _compare("compare-finetune-confirmed.json", "distilbert/distilgpt2"))
    (only,) = _claims(model)
    assert only.agrees and only.value == "distilbert/distilgpt2"


def test_the_note_keeps_the_kits_name_beside_the_hub_id() -> None:
    """Of several base models, the claim's value is the Hub id of the one
    the match is; the kit's own name is not lost."""
    model = _two_bases("acme/other", "openai-community/gpt2")
    _enrich(model, _scan())
    claims = _claims(model)
    assert [c.value for c in claims] == ["openai-community/gpt2"] * 2
    assert all(str(c.note).endswith("; the kit names it gpt2") for c in claims)


def test_the_note_repeats_no_name_the_value_already_is() -> None:
    model = _two_bases("acme/one", "acme/two")
    _enrich(model, _scan())
    assert not any("the kit names it" in str(c.note) for c in _claims(model))


@pytest.mark.parametrize(
    ("model", "result"),
    [
        # A compare's candidate is the base as the run was given it.
        (
            _model("https://huggingface.co/distilbert/distilgpt2"),
            _compare(
                "compare-finetune-confirmed.json",
                "https://huggingface.co/distilbert/distilgpt2",
            ),
        ),
        # A padded id is the value itself.
        (
            _two_bases("acme/other", "openai-community/gpt2"),
            _scan(model_id=" openai-community/gpt2 "),
        ),
    ],
    ids=["compare-of-a-url", "padded-scan-id"],
)
def test_the_note_adds_no_name_that_says_the_value_again(
    model: AiModelMetadata, result: RunResult
) -> None:
    _enrich(model, result)
    claims = _claims(model)
    assert claims and not any("the kit names it" in str(c.note) for c in claims)
