# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a bound Model Provenance Kit report does to a model: fills only what
is absent (``declared``, the kit and the report its source), the family from
a confirmed match only, and the conflict, config and count lines.

See also: :mod:`tests.assemble.test_ai_provenance_kit` (the SBOM).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model import BaseModelReference
from pitloom.enrich.provenance_kit import ProvenanceKitEnricher, read_report
from pitloom.logging_config import CODE_ATTR
from tests._provenance_kit import bound_copy

pytestmark = pytest.mark.platform

_LOG = "pitloom.enrich.provenance_kit"


def _run(
    tmp: Path,
    captures: list[tuple[str, str]],
    model: AiModelMetadata,
    caplog: pytest.LogCaptureFixture,
) -> list[tuple[int, str | None, str]]:
    """Bind each capture (name, compare side) to *model*'s folder in *tmp*;
    return the lines said (level, code, text)."""
    folder = tmp / "hf"
    folder.mkdir(exist_ok=True)
    reports = []
    for index, (name, side) in enumerate(captures):
        path = bound_copy(name, tmp / f"r{index}.json", str(folder), side=side)
        reports.append(read_report(path.read_bytes(), path.name))
    kit = ProvenanceKitEnricher(reports)
    with caplog.at_level(logging.INFO, logger=_LOG):
        kit.enrich(model, model_dir=folder)
        kit.finish()
    return [
        (r.levelno, getattr(r, CODE_ATTR, None), r.getMessage())
        for r in caplog.records
        if r.name.startswith(_LOG)
    ]


def _codes(lines: list[tuple[int, str | None, str]]) -> list[str | None]:
    return [code for level, code, _ in lines if level >= logging.WARNING]


def test_model_info_fills_only_what_is_absent(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    model = AiModelMetadata(
        type_of_model="llama",
        hyperparameters={"vocab_size": 1},
        provenance={
            "type_of_model": "Source: the file",
            "hyperparameters.vocab_size": "x",
        },
        parameter_count=5,
    )
    _run(tmp_path, [("scan-confirmed.json", "")], model, caplog)
    assert model.type_of_model == "llama"  # the file's statement wins
    assert model.hyperparameters["vocab_size"] == 1
    assert model.parameter_count == 5
    assert model.architecture == "GPT2LMHeadModel"
    assert model.hyperparameters["hidden_size"] == 768
    assert "hidden_act" not in model.hyperparameters  # null in the report
    assert model.hyperparameters["intermediate_size"] == 0  # as the report states it
    (finding,) = model.provenance_findings
    # the bound copy holds this test's folder, so the digest is data, not literal
    digest = finding.report.sha256
    assert len(digest) == 64
    source = f"Source: Model Provenance Kit | File: r0.json | Value: sha256:{digest}"
    assert model.provenance["hyperparameters.hidden_size"] == (
        f"{source} | Field: model_info.hidden_size | Evidence: declared"
    )
    assert model.provenance["type_of_model"] == "Source: the file"


def test_a_stated_parameter_count_is_declared_never_measured(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    model = AiModelMetadata()
    _run(tmp_path, [("scan-confirmed.json", "")], model, caplog)
    assert model.parameter_count == 137022720
    assert model.provenance["parameter_count"].endswith(
        "| Field: model_info.num_parameters | Evidence: declared"
    )


@pytest.mark.parametrize(
    ("capture", "family"),
    [
        ("scan-confirmed.json", "GPT"),
        ("scan-base-not-in-database.json", None),  # every candidate Not Matched
        ("scan-metadata-only.json", None),  # mfi_only, unverified
    ],
)
def test_the_family_comes_from_a_confirmed_match_only(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, capture: str, family: str | None
) -> None:
    model = AiModelMetadata()
    _run(tmp_path, [(capture, "")], model, caplog)
    assert model.model_family == family
    assert len(model.provenance_findings[0].candidates) == 3  # all kept


def test_a_stated_family_wins(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    model = AiModelMetadata(model_family="gpt2")
    _run(tmp_path, [("scan-confirmed.json", "")], model, caplog)
    assert model.model_family == "gpt2"


_GPT2 = BaseModelReference("openai-community/gpt2")
_DISTIL = BaseModelReference("distilbert/distilgpt2")


@pytest.mark.parametrize(
    ("captures", "declared", "codes"),
    [
        # Only the base differs: the weights confirm gpt2, another is declared.
        (
            [("scan-confirmed.json", "")],
            [BaseModelReference("acme/other")],
            ["base-model-conflict"],
        ),
        # Only the config differs: no confirmed match, no Not Matched compare.
        (
            [("compare-config-inconsistent.json", "model_a")],
            [_GPT2],
            ["model-config-conflict"],
        ),
        # They agree.
        ([("scan-confirmed.json", "")], [_DISTIL, _GPT2], []),
        ([("compare-finetune-confirmed.json", "model_b")], [_DISTIL], []),
        # Nothing declared: nothing to disagree with.
        ([("scan-confirmed.json", "")], None, []),
        # A compare against the declared base is Not Matched.
        (
            [("compare-unrelated-not-matched.json", "model_b")],
            [_DISTIL],
            ["base-model-conflict"],
        ),
        # A compare against another model than the declared base, or none.
        (
            [("compare-unrelated-not-matched.json", "model_b")],
            [BaseModelReference("acme/other")],
            [],
        ),
        (
            [("compare-unrelated-not-matched.json", "model_b")],
            [],
            [],
        ),
        # The first declared base is another; the second is the one compared.
        (
            [("compare-unrelated-not-matched.json", "model_b")],
            [BaseModelReference("acme/other"), _DISTIL],
            ["base-model-conflict"],
        ),
        # A short name the family id cannot tie to the declared owner.
        (
            [("scan-confirmed.json", "")],
            [BaseModelReference("someone/gpt2")],
            ["base-model-ambiguous"],
        ),
        # The other model is a local path.
        (
            [("compare-local-folders.json", "model_b")],
            [_DISTIL],
            ["base-model-ambiguous"],
        ),
    ],
    ids=[
        "base-only",
        "config-only",
        "agree",
        "agree-compare",
        "none-declared",
        "not-matched",
        "not-matched-other-base",
        "not-matched-no-bases",
        "not-matched-second-base",
        "short-name",
        "local-path",
    ],
)
def test_a_disagreement_is_said_and_both_records_kept(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    captures: list[tuple[str, str]],
    declared: list[BaseModelReference] | None,
    codes: list[str],
) -> None:
    model = AiModelMetadata(base_models=declared)
    before = [r.model_id for r in declared or []]
    lines = _run(tmp_path, captures, model, caplog)
    assert _codes(lines) == codes
    assert [r.model_id for r in model.base_models or []] == before  # never retyped


def test_the_config_line_names_declared_and_observed(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    lines = _run(
        tmp_path,
        [("compare-config-inconsistent.json", "model_a")],
        AiModelMetadata(),
        caplog,
    )
    (text,) = [t for _, code, t in lines if code == "model-config-conflict"]
    assert "vocab_size declared 32000 observed 50257" in text
    assert "num_hidden_layers declared 12 observed 6" in text


def test_the_other_side_s_config_entries_are_not_the_models(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The entries name ``model_a``; bound by ``model_b`` they are the other
    model's config."""
    lines = _run(
        tmp_path,
        [("compare-config-inconsistent.json", "model_b")],
        AiModelMetadata(),
        caplog,
    )
    assert "model-config-conflict" not in _codes(lines)


def test_unconfirmed_candidates_are_one_count(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    lines = _run(
        tmp_path, [("scan-base-not-in-database.json", "")], AiModelMetadata(), caplog
    )
    infos = [t for level, _, t in lines if level == logging.INFO]
    assert infos == [
        "FILE=r0.json: 3 candidate(s) not confirmed by the weights for model unknown; "
        "no relationship recorded"
    ]


def test_a_report_binding_no_model_is_said_once(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = bound_copy("scan-confirmed.json", tmp_path / "r.json", "acme/elsewhere\n::x")
    kit = ProvenanceKitEnricher([read_report(path.read_bytes(), "r.json")])
    model = AiModelMetadata()
    with caplog.at_level(logging.WARNING, logger=_LOG):
        assert not kit.enrich(model, model_dir=tmp_path).fields
        kit.finish()
    (record,) = caplog.records
    assert getattr(record, CODE_ATTR) == "provenance-report-no-effect"
    assert "\n" not in record.getMessage()  # the subject is escaped
    assert "acme/elsewhere\\n::x" in record.getMessage()
    assert not model.provenance_findings


def test_the_order_reports_are_given_in_never_matters(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Two scans filling one field: the one whose report digest sorts first
    fills it, whichever is given first."""
    pair = [("scan-confirmed.json", ""), ("scan-base-not-in-database.json", "")]
    seen = []
    for order in (pair, pair[::-1]):
        model = AiModelMetadata()
        _run(tmp_path, order, model, caplog)
        first = model.provenance_findings[0].report.sha256
        assert (
            f"sha256:{first}" in model.provenance["hyperparameters.num_hidden_layers"]
        )
        seen.append((model.hyperparameters["num_hidden_layers"], first))
    assert seen[0] == seen[1]
    assert seen[0][1] < model.provenance_findings[1].report.sha256


def test_a_field_held_at_a_higher_level_is_left_and_not_reported(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The value is absent but its entry says measured: the kit's declared
    statement neither sets it nor is listed as an enrichment."""
    folder = tmp_path / "hf"
    folder.mkdir()
    path = bound_copy("scan-confirmed.json", tmp_path / "r.json", str(folder))
    held = "Source: the weights | Evidence: measured"
    model = AiModelMetadata(provenance={"parameter_count": held})
    kit = ProvenanceKitEnricher([read_report(path.read_bytes(), "r.json")])
    with caplog.at_level(logging.WARNING, logger=_LOG):
        result = kit.enrich(model, model_dir=folder)
    assert model.parameter_count is None
    assert model.provenance["parameter_count"] == held
    assert "parameter_count" not in [f.field for f in result.fields]
    assert "architecture" in [f.field for f in result.fields]  # the rest is filled
