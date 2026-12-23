# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0
"""Tests for pitloom.core.base_model_caller: the base models a library
caller states of a model are the SBOM author's (owner ruling R-13), those
Pitloom read keep their claims, and a difference is one ``conflict/1``.

See also: :mod:`tests.assemble.test_caller_stated_facts` (the SBOM) and
:mod:`tests.enrich.test_readme_base_conflict` (a card against a model).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import copy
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
from pitloom.core.claim.entry import entry_claims
from pitloom.core.field_conflict import conflict_candidates
from pitloom.core.legacy_entry import claims_entry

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
    found = conflict_candidates(model.base_model_conflicts)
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
    model.provenance["base_model"] = " from my paper "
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
