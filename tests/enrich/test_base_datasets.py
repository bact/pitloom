# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The datasets of each base model's own Hub card are read only with
enrichment on and not offline, after the card enricher, once per base model
per run, on every route that enriches.

See also: tests/extract/remote/test_huggingface_base.py (the read) and
tests/assemble/test_ai_lineage_datasets.py (the SBOM).
"""

# pylint: disable=missing-function-docstring,redefined-outer-name

from __future__ import annotations

import logging
import sys
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pitloom.core.ai_metadata import AiModelFormatInfo, AiModelMetadata
from pitloom.core.base_model import BaseModelReference
from pitloom.core.enrich_config import EnrichConfig
from pitloom.enrich import base_datasets, run_enrichers, run_enrichers_for_models
from pitloom.enrich.base_datasets import BaseModelDatasetsEnricher
from pitloom.extract.remote import huggingface_base as base
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import CodedImportError, code_of
from pitloom.messages.models import LIBRARY_MISSING

pytestmark = pytest.mark.platform

_SOURCE = "base-model-datasets"


@pytest.fixture
def info() -> Iterator[MagicMock]:
    """The Hub: ``org/base`` states two datasets; ``org/none`` none."""
    cards = {"org/base": {"datasets": ["o/d", "o/e"]}, "org/none": {}}
    infos = MagicMock(return_value={"sha": "abc", "tags": []})
    with (
        patch.object(base, "_base_info", infos),
        patch.object(
            base,
            "read_base_card",
            side_effect=lambda _hub, repo, _rev: cards.get(repo, {}),
        ),
        patch.object(base, "add_hub_dataset_metadata"),
    ):
        yield infos


def _model(*ids: str) -> AiModelMetadata:
    return AiModelMetadata(
        name="ft", base_models=[BaseModelReference(model_id) for model_id in ids]
    )


@pytest.mark.parametrize(
    "config",
    [
        EnrichConfig(),
        EnrichConfig(local=False, offline=True),
        EnrichConfig(local=True, offline=True),
    ],
    ids=["enrichment-off", "off-and-offline", "offline"],
)
def test_nothing_is_asked_without_enrichment_or_when_offline(
    info: MagicMock, config: EnrichConfig
) -> None:
    model = _model("org/base")
    results = run_enrichers(model, config, None)
    assert _SOURCE not in [r.source_name for r in results]
    info.assert_not_called()
    assert model.base_models is not None and model.base_models[0].datasets is None


def test_enrichment_on_reads_each_base_and_names_it_in_the_result(
    info: MagicMock,
) -> None:
    model = _model("org/base", "org/none", "not a hub id")
    results = run_enrichers(model, EnrichConfig(local=True), None)
    (result,) = [r for r in results if r.source_name == _SOURCE]
    assert [(f.field, f.after, f.role) for f in result.fields] == [
        ("base_model_datasets:org/base", "o/d, o/e", "declared")
    ]  # org/none states none: nothing changed
    assert "base model org/base" in result.fields[0].source
    assert [r.datasets is None for r in model.base_models or []] == [False, False, True]
    assert [c.args[0].hub_id for c in info.call_args_list] == ["org/base", "org/none"]


@pytest.mark.usefixtures("info")
def test_a_card_adds_its_base_models_before_their_datasets_are_read(
    tmp_path: Path,
) -> None:
    (tmp_path / "README.md").write_bytes(b"---\nbase_model: org/base\n---\n")
    model = AiModelMetadata(name="ft")
    results = run_enrichers(model, EnrichConfig(local=True), tmp_path)
    assert [r.source_name for r in results] == ["readme", _SOURCE]
    assert model.base_models is not None
    assert [d.metadata.name for d in model.base_models[0].datasets or []] == [
        "o/d",
        "o/e",
    ]


def test_a_base_two_models_name_is_asked_once_per_run(
    info: MagicMock, tmp_path: Path
) -> None:
    models = [_model("org/base"), _model("ORG/base")]
    for index, model in enumerate(models):
        model.format_info = AiModelFormatInfo(physical_path=f"m{index}/model.gguf")
    run_enrichers_for_models(models, EnrichConfig(local=True), tmp_path)
    info.assert_called_once()
    assert all(
        r.datasets and len(r.datasets) == 2 for m in models for r in m.base_models or []
    )
    # a second run is a second ask
    run_enrichers(_model("org/base"), EnrichConfig(local=True), None)
    assert info.call_count == 2


def test_the_hub_client_missing_is_one_coded_warning(
    info: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    enricher = BaseModelDatasetsEnricher()
    models = [_model("org/base"), _model("org/base")]
    with (
        patch.dict(sys.modules, {"huggingface_hub": None}),
        caplog.at_level(logging.WARNING),
    ):
        results = [enricher.enrich(model, model_dir=None) for model in models]
    assert [r.fields for r in results] == [[], []]
    info.assert_not_called()
    (record,) = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert getattr(record, CODE_ATTR) == LIBRARY_MISSING.code
    assert "huggingface_hub" in record.getMessage()


def test_a_base_that_holds_its_datasets_is_not_asked_again(info: MagicMock) -> None:
    model = _model("org/base")
    enricher = BaseModelDatasetsEnricher()
    assert len(enricher.enrich(model, model_dir=None).fields) == 1
    assert not enricher.enrich(model, model_dir=None).fields
    info.assert_called_once()


@pytest.mark.parametrize(
    "error",
    [
        ImportError("DLL load failed\nWARNING: forged"),
        ModuleNotFoundError("No module named 'numpy'", name="numpy"),
        RuntimeError("broken install"),
    ],
    ids=["import-error", "other-module-missing", "not-an-import-error"],
)
def test_a_hub_client_that_is_installed_but_broken_stops_the_run(
    info: MagicMock, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    """Only the client itself being absent is a warning: a broken install
    raises ``library-unusable``, its text on one line."""

    def broken(_name: str) -> None:
        raise error

    monkeypatch.setattr(base_datasets, "__import__", broken, raising=False)
    with pytest.raises(CodedImportError) as caught:
        BaseModelDatasetsEnricher().enrich(_model("org/base"), model_dir=None)
    assert code_of(caught.value) == "library-unusable"
    assert "\n" not in str(caught.value)
    assert caught.value.__cause__ is error
    info.assert_not_called()
