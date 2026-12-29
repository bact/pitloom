# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""Tests for pitloom.core.base_model_caller: the base models a library
caller states of a model are the SBOM author's (owner ruling R-13), those
Pitloom read keep their claims, and a difference is one conflict record.

See also: :mod:`tests.assemble.test_caller_stated_facts` (the SBOM) and
:mod:`tests.enrich.test_readme_base_conflict` (a card against a model).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import copy
import dataclasses
import logging
from typing import Any

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_caller import (
    mark_read,
    settle_caller_bases,
    with_caller_bases,
)
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_model_statements import BaseStatement
from pitloom.core.base_models import CARD_NO_BASE_DRAWN_NOTE
from pitloom.core.claim.entry import entry_claims
from pitloom.core.legacy_entry import claims_entry
from pitloom.messages import CodedValueError
from tests._claim_entries import words_entry
from tests._conflicts import base_candidates

_CONFLICT = "model-field-conflict/card-base-models"
_PLACEHOLDER = "model-field-invalid/base-placeholder"
_HF = "https://huggingface.co"


def _claim(location: str, asserter: Any = cm.ORIGINATOR) -> cm.Claim:
    source = cm.SourceRef(
        label="m.gguf", kind=cm.KIND_ARTIFACT_CONTENT, location=location
    )
    return cm.Claim(
        field="base_model", source=source, asserter=asserter, basis=cm.DECLARED
    )


def _read(*texts: str) -> AiModelMetadata:
    """A model whose base models *texts* Pitloom read, claim ``k<index>``
    each; the first with a detail and a relation."""
    model = AiModelMetadata(name="m", base_models=list(texts))
    claims = [_claim(f"k{index}") for index in range(max(len(texts), 1))]
    model.provenance["base_model"] = claims_entry(*claims)
    if texts:
        model.base_model_details = {0: BaseDetail(False, version="1")}
        model.base_model_relations_at = {0: ("converted",)}
    mark_read(model)
    return model


def _stated(model: AiModelMetadata) -> list[tuple[str, str | None]]:
    """The asserter and location of each base-model claim (a caller's has
    no location)."""
    entry = model.provenance["base_model"]
    assert isinstance(entry, cm.ClaimText)
    return [
        (str(c.asserter), str(c.source.location) if c.source.location else None)
        for c in entry_claims(entry) or ()
        if c.source
    ]


_CALLER = ("sbom-author", None)


def _codes(caplog: pytest.LogCaptureFixture) -> list[object]:
    return [getattr(r, "pitloom_code", None) for r in caplog.records]


def test_what_pitloom_read_is_no_caller_s(caplog: pytest.LogCaptureFixture) -> None:
    for model in (_read("org/a"), _read(), AiModelMetadata(name="m")):
        before = copy.deepcopy(model)
        assert with_caller_bases(model) is model
        settle_caller_bases(model)
        assert model == before
    assert not caplog.records


@pytest.mark.parametrize(
    ("bases", "extra", "drawn", "said"),
    [
        (["org/a", "org/b"], {}, ["org/a", "org/b"], 0),
        ([], {}, [], 0),
        (["none"], {}, [], 1),
        (["N/A", "none"], {}, [], 2),
        (["none", "org/a"], {}, ["org/a"], 1),
        (["", "org/a"], {}, ["org/a"], 0),
        (None, {"hf.base_model": "org/a"}, ["org/a"], 0),
    ],
    ids=[
        "two",
        "states-none",
        "none",
        "placeholder-and-none",
        "none-and-one",
        "blank-and-one",
        "hub-part",
    ],
)
def test_a_caller_s_base_models_are_the_sbom_author_s(
    caplog: pytest.LogCaptureFixture,
    bases: list[str] | None,
    extra: dict[str, Any],
    drawn: list[str],
    said: int,
) -> None:
    model = AiModelMetadata(name="m", base_models=bases, extra_data=extra)
    with caplog.at_level(logging.INFO, logger="pitloom"):
        settled = with_caller_bases(model)
    assert settled.base_models == drawn
    assert _stated(settled) == [_CALLER] * max(len(drawn), 1)
    assert not settled.base_model_conflicts
    assert _codes(caplog) == [_PLACEHOLDER] * said
    # The caller's own object is not written, and a settled one is settled.
    assert model.base_models == bases and not model.provenance
    assert with_caller_bases(settled) is settled


@pytest.mark.parametrize("words", [["UNKNOWN"], ["n/a", " "], [""]])
def test_a_placeholder_states_nothing(words: list[str]) -> None:
    """The next source is asked: what Pitloom read, or nothing."""
    alone = AiModelMetadata(name="m", base_models=list(words))
    settle_caller_bases(alone)
    assert alone.base_models is None and not alone.provenance
    model = _read("org/a")
    before = copy.deepcopy(model)
    model.base_models = list(words)
    settle_caller_bases(model)
    assert model == before


@pytest.mark.parametrize(
    ("read", "caller", "stated", "conflict"),
    [
        (["org/a"], ["org/b"], [_CALLER], ["org/b", "org/a"]),
        (["org/a"], ["org/a", "org/b"], [("originator", "k0"), _CALLER], None),
        (["org/a", "org/b"], ["org/b"], [("originator", "k1")], None),
        (["org/a"], [], [_CALLER], ["", "org/a"]),
        ([], ["org/a"], [_CALLER], ["org/a", ""]),
        (["org/a"], [f"{_HF}/org/A"], [_CALLER], []),
        (["org/a"], ["none"], [_CALLER], ["", "org/a"]),
        (["org/b", "org/a"], ["org/a", "org/b"], [("originator", "k1")] * 1, []),
    ],
    ids=[
        "another",
        "one-more",
        "one-less",
        "states-none",
        "source-states-none",
        "another-spelling",
        "none",
        "another-order",
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_a_caller_s_against_the_source_s(
    caplog: pytest.LogCaptureFixture,
    read: list[str],
    caller: list[str],
    stated: list[tuple[str, str | None]],
    conflict: list[str] | None,
) -> None:
    """The caller's are drawn; another spelling or order of the same base
    models is no conflict (*conflict*: the candidates; ``None``: some)."""
    model = _read(*read)
    model.base_models = caller
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        settle_caller_bases(model)
    assert model.base_models == [text for text in caller if text != "none"]
    assert _stated(model)[: len(stated)] == stated
    found = base_candidates(model)
    if conflict is not None:
        assert [c["value"] for c in found] == conflict
    differs = conflict is None or bool(conflict)
    assert _codes(caplog) == [_CONFLICT] * differs
    assert bool(found) == differs
    if stated == [_CALLER] and differs:
        roles = [c["role"] for c in found]
        assert roles == ["sbomAuthorSupplied"] + ["declared"] * (len(roles) - 1)


def test_what_the_reader_recorded_moves_with_its_base_model() -> None:
    model = _read("org/a", "org/b")
    model.base_models = ["org/c", "unknown", "org/a"]
    settle_caller_bases(model)
    assert model.base_models == ["org/c", "org/a"]
    assert model.base_model_details == {1: BaseDetail(False, version="1")}
    assert model.base_model_relations_at == {1: ("converted",)}
    assert _stated(model) == [_CALLER, ("originator", "k0")]


def test_what_the_caller_states_beside_its_base_models_stands() -> None:
    model = _read("org/a")
    model.base_models = ["org/c", "org/a"]
    model.base_model_relations_at = {0: ("finetune",)}
    settle_caller_bases(model)
    assert model.base_model_relations_at == {0: ("finetune",)}


@pytest.mark.parametrize("texts", [["org/a"], ["org/b"]], ids=["same", "another"])
def test_a_caller_s_own_words_are_the_note(texts: list[str]) -> None:
    model = _read("org/a")
    model.base_models = texts
    model.provenance["base_model"] = words_entry("base_model", "from my paper")
    settle_caller_bases(model)
    entry = model.provenance["base_model"]
    assert isinstance(entry, cm.ClaimText)
    (claim,) = entry_claims(entry) or ()
    assert (claim.asserter, claim.note) == (cm.SBOM_AUTHOR, "from my paper")
    assert bool(model.base_model_conflicts) == (texts != ["org/a"])


@pytest.mark.parametrize("read", [True, False])
def test_a_caller_s_own_claims_stand(read: bool) -> None:
    """A caller that says who stated each base model is believed."""
    model = _read("org/a") if read else AiModelMetadata(name="m")
    model.base_models = ["org/b"]
    model.provenance["base_model"] = claims_entry(_claim("mine", cm.OTHER_PARTY))
    settle_caller_bases(model)
    assert _stated(model) == [("other-party", "mine")]


def test_a_dropped_entry_is_the_source_s_again() -> None:
    """A caller that removes the entry of what Pitloom read loses none."""
    model = _read("org/a")
    entry = model.provenance.pop("base_model")
    settle_caller_bases(model)
    assert model.provenance["base_model"] == entry


def test_a_source_with_no_claim_of_each_gives_no_conflict() -> None:
    model = AiModelMetadata(name="m", base_models=["org/a"])
    mark_read(model)
    model.base_models = ["org/b"]
    settle_caller_bases(model)
    assert not model.base_model_conflicts and _stated(model) == [_CALLER]


_FT = "base_model_relation"


def _relation(kind: Any, location: str, note: str | None = None) -> cm.Claim:
    source = cm.SourceRef(label="s", kind=kind, location=location)
    return cm.Claim(
        field=_FT, source=source, asserter=cm.ORIGINATOR, basis=cm.DECLARED, note=note
    )


_CONVERTED = _relation(cm.KIND_ARTIFACT_CONTENT, "k")
_CARD = _relation(cm.KIND_CARD, "#/r")
_UNAPPLIED = _relation(cm.KIND_CARD, "#/r", CARD_NO_BASE_DRAWN_NOTE)
_TAGGED = _relation(cm.KIND_REGISTRY, "#/tags/0")


@pytest.mark.parametrize(
    ("kept", "claims"),
    [
        (["org/a", "org/z"], [_CONVERTED]),
        (["org/b", "org/z"], [_CARD]),
        (["org/c", "org/z"], [_TAGGED]),
        (["org/z"], []),
        (["org/a", "org/b", "org/c", "org/z"], [_CONVERTED, _CARD, _TAGGED]),
    ],
    ids=["file-s", "card-s", "tag-s", "none", "all"],
)
def test_the_claim_of_a_dropped_base_s_relation_goes_with_it(
    kept: list[str], claims: list[cm.Claim]
) -> None:
    model = _read("org/a", "org/b", "org/c")
    model.base_model_relations_at[1] = ("distill",)
    model.base_model_relations = {"org/c": "merge"}
    model.provenance[_FT] = claims_entry(_CONVERTED, _CARD, _TAGGED)
    mark_read(model)
    model.base_models = kept
    settle_caller_bases(model)
    entry = model.provenance.get(_FT)
    held = entry_claims(entry) if isinstance(entry, cm.ClaimText) else ()
    assert [c.source for c in held or ()] == [c.source for c in claims]


def test_a_relation_claim_that_is_of_no_base_stays() -> None:
    model, mine = _read("org/a"), words_entry(_FT, "my own words")
    model.provenance[_FT] = claims_entry(_CONVERTED, _UNAPPLIED)
    model.base_models = ["org/z"]
    settle_caller_bases(model)
    assert model.provenance[_FT] == claims_entry(_UNAPPLIED)
    model.base_models, model.provenance[_FT] = ["org/y"], mine  # no relation is stated
    settle_caller_bases(model)
    assert _FT not in model.provenance


def test_a_caller_after_a_recorded_conflict_repeats_no_candidate() -> None:
    """One candidate per value and source, whatever its Note, with the
    record already there; its Note is kept."""
    model = _read("org/a", "org/b")
    note = dataclasses.replace(_claim("k0"), note="file only")
    noted = BaseStatement("org/a", note)
    model.base_model_conflicts = (noted, BaseStatement("org/b", _claim("k1")))
    model.base_models = ["org/z", "org/b"]
    settle_caller_bases(model)
    found = base_candidates(model)
    assert [c["value"] for c in found] == ["org/z", "org/b", "org/a"]
    assert found[2].get("source") == cm.claim_string(note)


def test_a_claim_of_another_value_is_no_claim_of_the_base_model() -> None:
    """The caller's ``Value`` says ``org/z`` where the base model is
    ``org/b``: the caller's claim of it, that one as its ``Note``."""
    for bases in (["org/a", "org/b"], ["org/a", "org/c"]):
        model = _read("org/a", "org/b")
        named = [
            dataclasses.replace(_claim(f"c{at}"), value=text)
            for at, text in enumerate(("org/a", "org/z"))
        ]
        model.base_models = bases
        model.provenance["base_model"] = claims_entry(*named)
        entry = with_caller_bases(model).provenance["base_model"]
        assert isinstance(entry, cm.ClaimText)
        first, second = entry_claims(entry) or ()
        assert first == named[0]
        assert (second.asserter, second.value) == (cm.SBOM_AUTHOR, None)
        assert second.note == cm.claim_string(named[1])


@pytest.mark.parametrize(
    ("value", "stated"),
    [
        (None, ["mine", "mine"]),
        ("org/b", [None, "mine"]),
        ("org/z", ["mine", "mine"]),
    ],
    ids=["of-each", "of-one", "of-none"],
)
@pytest.mark.parametrize("read", [True, False])
def test_one_claim_for_several_base_models_is_not_lost(
    value: str | None, stated: list[str | None], read: bool
) -> None:
    """``claim_text()`` gives one claim; a ``Value`` says which it is of."""
    model = _read("org/a") if read else AiModelMetadata(name="m")
    model.base_models = ["org/a", "org/b"]
    claim = dataclasses.replace(_claim("k", cm.OTHER_PARTY), value=value, note="mine")
    model.provenance["base_model"] = cm.claim_text(claim)
    settle_caller_bases(model)
    entry = model.provenance["base_model"]
    assert isinstance(entry, cm.ClaimText)
    claims = entry_claims(entry) or ()
    assert len(claims) == 2
    for own, note in zip(claims, stated, strict=True):
        if value == "org/z":
            assert (own.asserter, own.note) == (cm.SBOM_AUTHOR, cm.claim_string(claim))
        elif note is None:
            assert own.asserter == (cm.ORIGINATOR if read else cm.SBOM_AUTHOR)
            assert own.note is None
        else:
            assert own == claim


def test_claims_of_some_of_the_base_models_are_the_caller_s_of_each() -> None:
    model = AiModelMetadata(name="m", base_models=["org/a", "org/b", "org/c"])
    model.provenance["base_model"] = claims_entry(_claim("k0"), _claim("k1"))
    settle_caller_bases(model)
    assert [who for who, _ in _stated(model)] == ["sbom-author"] * 3


@pytest.mark.parametrize("value", [None, "org/b"])
def test_a_claim_for_several_base_models_keeps_the_rules(value: str | None) -> None:
    """The others are written from it."""
    model = AiModelMetadata(name="m", base_models=["org/a", "org/b"])
    broken = dataclasses.replace(_claim("k", cm.AI_AGENT), value=value)
    model.provenance["base_model"] = cm.claim_text(broken)
    with pytest.raises(CodedValueError, match="base_model: .*asserter-basis-pair"):
        settle_caller_bases(model)


def test_a_list_unset_takes_what_was_read_with_it() -> None:
    model = _read("org/a")
    model.provenance[_FT] = claims_entry(_CONVERTED)
    model.base_models = None
    kept = copy.deepcopy(model)
    settled = with_caller_bases(model)
    assert not settled.base_model_details and not settled.base_model_relations_at
    assert settled.base_models is None and not settled.provenance
    # What the caller changed is the caller's.
    kept.base_model_details = {0: BaseDetail(False, version="9")}
    kept.base_model_relations_at = {0: ("merge",)}
    kept.provenance["base_model"] = "mine"
    settled = with_caller_bases(kept)
    assert settled.base_model_details and settled.base_model_relations_at
    assert settled.provenance["base_model"] == "mine"


@pytest.mark.parametrize("scalar", [False, True])
def test_a_caller_s_relation_has_the_caller_s_claim(scalar: bool) -> None:
    """After the one read, once."""
    model = _read("org/a", "org/b")
    model.provenance[_FT] = claims_entry(_CONVERTED)
    mark_read(model)
    if scalar:
        model.base_model_relation = "merge"
    else:
        model.base_model_relations_at[1] = ("merge",)
    settled = with_caller_bases(model)
    entry = settled.provenance[_FT]
    assert isinstance(entry, cm.ClaimText)
    assert [(c.asserter, c.kind) for c in entry_claims(entry) or ()] == [
        (cm.ORIGINATOR, cm.KIND_ARTIFACT_CONTENT),
        (cm.SBOM_AUTHOR, cm.KIND_CALLER),
    ]
    assert [one.base for one in settled.base_model_relation_statements] == ["org/b"]
    assert with_caller_bases(settled) is settled
    # A later list keeps it as long as the caller states one.
    settled.base_models = ["org/b"]
    assert "sbom-author" in with_caller_bases(settled).provenance[_FT]


def test_a_difference_of_a_file_entry_s_detail_is_one() -> None:
    """The source's detail counts: one name, two releases."""
    model = _read("org/a")
    model.base_model_details = {0: BaseDetail(False, version="2")}
    model.base_models = ["org/a", "org/a"]
    settle_caller_bases(model)
    assert model.base_model_conflicts
    model = _read("org/a")
    model.base_models = ["org/z"]
    settle_caller_bases(model)
    details = [one.detail for one in model.base_model_conflicts]
    assert details == [None, BaseDetail(False, version="1")]


def test_an_entry_no_base_model_is_left_of_goes() -> None:
    """Placeholders alone: an entry the caller wrote of them is no claim
    of what stands."""
    model = AiModelMetadata(name="m", base_models=["N/A"])
    model.provenance["base_model"] = words_entry("base_model", "mine")
    settle_caller_bases(model)
    assert model.base_models is None and "base_model" not in model.provenance
