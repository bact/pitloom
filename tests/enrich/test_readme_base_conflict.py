# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A local model card beside a model file that names other base models:
the union is the model's, the difference a ``conflict/1`` record and one
``WARNING:`` when both state something (a count of 0 and an empty list
are statements, an absent one is none); the card's relation on the card's
base models only, with its claim.

See also: :mod:`tests.enrich.test_readme_base_models` (what a card adds)
and :mod:`pitloom.enrich._readme_base_conflict`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_caller import mark_read
from pitloom.core.base_model_display import BaseDetail
from pitloom.core.base_models import CARD_NO_BASE_DRAWN_NOTE, CARD_STATES_NO_BASE_NOTE
from pitloom.core.claim.entry import entry_claims
from pitloom.core.field_conflict import UntypedConflict, conflict_candidates
from pitloom.core.legacy_entry import claims_entry
from pitloom.enrich._readme_base_conflict import FILE_ONLY_NOTE
from pitloom.enrich.readme import ReadmeEnricher
from tests._conflicts import held_as
from tests._enrichment import found_fields

pytestmark = pytest.mark.platform  # a card written and read

_CODE = "model-field-conflict/card-base-models"


def _header(*locations: str, field: str = "base_model") -> str:
    return claims_entry(
        *(
            cm.Claim(
                field=field,
                source=cm.SourceRef(
                    label="m.gguf",
                    kind=cm.KIND_ARTIFACT_CONTENT,
                    location=location,
                ),
                asserter=cm.ORIGINATOR,
                basis=cm.DECLARED,
            )
            for location in locations
        )
    )


def _gguf(bases: list[str], **at: tuple[str, ...]) -> AiModelMetadata:
    """A model as the GGUF reader gives it: one claim per base model, a
    count of 0's claim for none."""
    keys = [f"general.base_model.{i}.repo_url" for i in range(len(bases))]
    return AiModelMetadata(
        name="m",
        base_models=bases,
        base_model_relations_at={int(k): v for k, v in at.items()},
        provenance={"base_model": _header(*(keys or ["general.base_model.count"]))},
    )


def _enrich(
    tmp_path: Path, card: str, model: AiModelMetadata
) -> list[tuple[str, str | None]]:
    (tmp_path / "README.md").write_text(f"---\n{card}---\n", encoding="utf-8")
    result = ReadmeEnricher().enrich(model, model_dir=tmp_path)
    return found_fields(result)


def _candidates(model: AiModelMetadata) -> list[tuple[str, str]]:
    return [
        (c["value"], c["source"])
        for c in conflict_candidates(model.base_model_conflicts)
    ]


def _warned(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == _CODE and r.levelno == logging.WARNING
    ]


def test_a_count_of_0_beside_a_card_takes_the_card_s_bases(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Ruling 5: the file's 0 is a statement, no veto. The card's bases
    are the model's, the entry holds their claims only, and the record
    lists the file's "none" first."""
    model = _gguf([])
    fields = _enrich(tmp_path, "base_model: [org/a, org/b]\n", model)
    assert model.base_models == ["org/a", "org/b"]
    assert ("base_model", "org/a") in fields
    entry = model.provenance["base_model"]
    assert isinstance(entry, cm.ClaimText)
    assert [c.source.label for c in entry_claims(entry) or () if c.source] == [
        "README.md",
        "README.md",
    ]
    found = _candidates(model)
    assert [value for value, _ in found] == ["", "org/a", "org/b"]
    assert "Location: general.base_model.count" in found[0][1]
    (held,) = model.base_model_conflicts
    stands = [(cm.COEXISTING, value) for value in ("[]", "org/a", "org/b")]
    assert held_as(held) == (stands, cm.RULE_NO_RULE)
    assert _warned(caplog) == [
        f"FILE={tmp_path / 'README.md'}: model card and model file differ on 2 "
        "base model(s); each either names linked, the difference recorded"
    ]


def test_bases_the_two_name_apart_are_each_linked_and_recorded(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Ruling 3: union, made visible; a base only the file names is
    labelled, the model it was converted from is not."""
    model = _gguf(
        ["https://huggingface.co/org/grand", "https://huggingface.co/org/src"],
        **{"1": ("converted",)},
    )
    _enrich(tmp_path, "base_model: org/parent\n", model)
    assert model.base_models == [
        "https://huggingface.co/org/grand",
        "https://huggingface.co/org/src",
        "org/parent",
    ]
    found = _candidates(model)
    assert [value for value, _ in found] == [*(model.base_models or [])]
    assert f"Note: {FILE_ONLY_NOTE}" in found[0][1]
    assert "Note:" not in found[1][1] and "Note:" not in found[2][1]
    assert "Source: README.md" in found[2][1]
    (held,) = model.base_model_conflicts
    stands = [(cm.COEXISTING, value) for value in model.base_models or []]
    assert held_as(held) == (stands, cm.RULE_NO_RULE)
    assert len(_warned(caplog)) == 1 and "differ on 3 base" in _warned(caplog)[0]


def test_a_card_s_empty_list_beside_a_file_s_bases_is_recorded(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    model = _gguf(["https://huggingface.co/org/a"])
    assert _enrich(tmp_path, "base_model: []\n", model) == []
    assert model.base_models == ["https://huggingface.co/org/a"]
    found = _candidates(model)
    assert [value for value, _ in found] == ["https://huggingface.co/org/a", ""]
    assert "#/base_model" in found[1][1]
    (held,) = model.base_model_conflicts
    stands = [(cm.COEXISTING, value) for value, _ in (found[0], ("[]", ""))]
    assert held_as(held) == (stands, cm.RULE_NO_RULE)
    assert "differ on 1 base" in _warned(caplog)[0]


@pytest.mark.parametrize(
    ("model", "card"),
    [
        (AiModelMetadata(name="m"), "base_model: [org/a]\n"),
        (AiModelMetadata(name="m"), "base_model: []\n"),
        (_gguf([]), "base_model: []\n"),
        (_gguf(["https://huggingface.co/org/a"]), "base_model: org/a\n"),
        (_gguf(["https://huggingface.co/org/a"]), "license: mit\n"),
        # The file names only the model itself: no base model either way.
        (_gguf(["https://huggingface.co/m"]), "base_model: []\n"),
    ],
    ids=[
        "file-absent",
        "file-absent-card-empty",
        "both-empty",
        "same",
        "card-absent",
        "file-names-itself-card-empty",
    ],
)
def test_no_difference_without_two_statements_that_differ(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    model: AiModelMetadata,
    card: str,
) -> None:
    _enrich(tmp_path, card, model)
    assert not model.base_model_conflicts
    assert _warned(caplog) == []


@pytest.mark.parametrize(
    ("bases", "card", "at"),
    [
        (
            ["https://huggingface.co/org/x"],
            "[org/a, org/b]",
            {1: ("quantized",), 2: ("quantized",)},
        ),
        (["org/a"], "org/a", {0: ("quantized",)}),
        (["https://huggingface.co/org/a"], "org/a", {1: ("quantized",)}),
        ([], "[org/a]", {0: ("quantized",)}),
    ],
    ids=["card-bases-only", "file-spelling-repeated", "card-spelling", "after-0"],
)
def test_the_card_s_relation_is_on_the_card_s_bases_only(
    tmp_path: Path, bases: list[str], card: str, at: dict[int, tuple[str, ...]]
) -> None:
    model = _gguf(bases)
    fields = _enrich(
        tmp_path, f"base_model: {card}\nbase_model_relation: quantized\n", model
    )
    assert model.base_model_relations_at == at
    assert ("base_model_relation", "quantized") in fields
    entry = model.provenance["base_model_relation"]
    assert isinstance(entry, cm.ClaimText)
    (claim,) = entry_claims(entry) or ()
    assert (claim.asserter, claim.basis) == (cm.ORIGINATOR, cm.DECLARED)
    assert claim.source is not None
    assert (claim.source.label, claim.source.location) == (
        "README.md",
        "#/base_model_relation",
    )


def test_the_card_s_relation_claim_follows_the_file_s(tmp_path: Path) -> None:
    model = _gguf(["https://huggingface.co/org/src"], **{"0": ("converted",)})
    model.provenance["base_model_relation"] = _header(
        "general.source.repo_url", field="base_model_relation"
    )
    _enrich(tmp_path, "base_model: org/src\nbase_model_relation: quantized\n", model)
    assert model.base_model_relations_at == {
        0: ("converted",),
        1: ("quantized",),
    }
    entry = model.provenance["base_model_relation"]
    assert isinstance(entry, cm.ClaimText)
    assert [c.source.label for c in entry_claims(entry) or () if c.source] == [
        "m.gguf",
        "README.md",
    ]


def test_a_relation_read_twice_is_stated_once(tmp_path: Path) -> None:
    model = AiModelMetadata(name="m")
    card = "base_model: org/a\nbase_model_relation: adapter\n"
    _enrich(tmp_path, card, model)
    _enrich(tmp_path, card, model)
    assert model.base_model_relations_at == {0: ("adapter",)}


@pytest.mark.parametrize(
    ("card", "note"),
    [
        ("base_model: org/a\nbase_model_relation: ' '\n", None),
        ("base_model: org/a\nbase_model_relation: N/A\n", None),
        ("base_model: org/a\nbase_model_relation: [quantized]\n", None),
        (
            "base_model: []\nbase_model_relation: quantized\n",
            CARD_STATES_NO_BASE_NOTE,
        ),
        ("base_model_relation: quantized\n", CARD_NO_BASE_DRAWN_NOTE),
    ],
    ids=["blank", "placeholder", "not-text", "no-base", "bases-absent"],
)
def test_no_relation_without_a_word_and_a_card_base(
    tmp_path: Path, card: str, note: str | None
) -> None:
    """No edge; a word with no base model is recorded, with its
    *note*."""
    model = AiModelMetadata(name="m")
    fields = _enrich(tmp_path, card, model)
    assert not model.base_model_relations_at
    claim = model.provenance.get("base_model_relation")
    assert (claim is None) == (note is None)
    assert note is None or str(claim).endswith(f" | Note: {note}")
    assert any(field == "base_model_relation" for field, _ in fields) == bool(note)


def test_a_held_entry_in_another_form_is_its_own_candidate(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A library caller's own text is the ``Note`` of its claim: each of
    its base models is a candidate of the SBOM author's."""
    model = AiModelMetadata(
        name="m", base_models=["org/x"], provenance={"base_model": "my notes"}
    )
    _enrich(tmp_path, "base_model: org/a\n", model)
    candidates = list(conflict_candidates(model.base_model_conflicts))
    first, second = candidates[0], candidates[-1]
    assert len(candidates) == 2
    assert (first["value"], first["role"]) == ("org/x", "sbomAuthorSupplied")
    assert first["source"].endswith(
        "Kind: caller | Asserter: sbom-author | Basis: declared | Note: my notes"
    )
    assert (second["value"], second["role"]) == ("org/a", "declared")
    (line,) = _warned(caplog)
    assert ": model card and library caller differ on 2 base model(s)" in line


@pytest.mark.parametrize(
    ("card", "differ"),
    [("./m", False), ("../org/m", True), ("[./m, ../m]", True)],
    ids=["path-of-the-entry", "path-of-another-entry", "two-paths-of-one-entry"],
)
def test_a_local_path_and_the_entry_written_from_it_do_not_differ(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, card: str, differ: bool
) -> None:
    """Owner ruling R-03: gguf-py writes the display name ``M`` from the
    card's ``./m``; the two are one base model, no difference recorded,
    unless another of the card's texts gives that entry too."""
    model = AiModelMetadata(
        name="acme/model",
        base_models=["M"],
        base_model_details={0: BaseDetail(True)},
        provenance={"base_model": _header("general.base_model.0.name")},
    )
    caplog.set_level(logging.WARNING, logger="pitloom")
    _enrich(tmp_path, f"base_model: {card}\n", model)
    codes = [getattr(r, "pitloom_code", None) for r in caplog.records]
    assert (_CODE in codes) is differ
    assert bool(model.base_model_conflicts) is differ


def test_a_card_read_again_is_one_record(tmp_path: Path) -> None:
    """The card's second reading states nothing new: one record, each
    statement once."""
    model = _gguf(["https://huggingface.co/org/a"])
    for _ in range(2):
        _enrich(tmp_path, "base_model: org/b\n", model)
    (held,) = model.base_model_conflicts
    values = ["https://huggingface.co/org/a", "org/b"]
    assert held_as(held)[0] == [(cm.COEXISTING, value) for value in values]
    assert [value for value, _ in _candidates(model)] == values


def test_a_card_beside_a_caller_over_a_file_is_two_records(tmp_path: Path) -> None:
    """The caller's over the file's by ``source-order``, then the union of
    the caller's and the card's: two rules, so two records."""
    model = _gguf(["https://huggingface.co/org/a"])
    mark_read(model)
    model.base_models = ["org/z"]
    _enrich(tmp_path, "base_model: org/b\n", model)
    first, second = model.base_model_conflicts
    assert held_as(first) == (
        [(cm.SELECTED, "org/z"), (cm.PASSED_OVER, "https://huggingface.co/org/a")],
        cm.RULE_SOURCE_ORDER,
    )
    stands = [(cm.COEXISTING, "org/z"), (cm.COEXISTING, "org/b")]
    assert held_as(second) == (stands, cm.RULE_NO_RULE)


def test_an_entry_with_no_claim_of_each_is_one_source(tmp_path: Path) -> None:
    """Base models held as read under an entry that is no claim are
    candidates of that entry."""
    model = AiModelMetadata(name="m", base_models=["o/a"])
    model.provenance["base_model"] = "by hand"
    mark_read(model)
    (tmp_path / "README.md").write_bytes(b"---\nbase_model: o/b\n---\n")
    ReadmeEnricher().enrich(model, model_dir=tmp_path)
    first, *_ = conflict_candidates(model.base_model_conflicts)
    assert (first["value"], first["source"]) == ("o/a", "by hand")
    assert isinstance(model.base_model_conflicts[0], UntypedConflict)


def test_a_count_of_0_under_an_entry_that_is_no_claim(tmp_path: Path) -> None:
    model = AiModelMetadata(name="m", base_models=[])
    model.provenance["base_model"] = "by hand"
    mark_read(model)
    _enrich(tmp_path, "base_model: o/b\n", model)
    found = conflict_candidates(model.base_model_conflicts)
    assert [c["value"] for c in found] == ["", "o/b"]
    assert [c["role"] for c in found] == ["declared", "declared"]
    assert found[0]["source"] == "by hand"
