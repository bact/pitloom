# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The runs of the Model Provenance Kit for each model of a folder,
through the enricher: a run, its claims and its lines are of the one file
the kit loads, and of none where it loads another, and a report saying no
weights were loaded gives no claim. The kit is a fake
(:mod:`tests._fake_kit`); the folders are real.

See also: :mod:`tests.enrich.provenance_kit.test_kit_folder` (the rule).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

from pathlib import Path

import pytest

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.claim.outcome_names import NO_CLAIM_NO_WEIGHT_SIGNALS
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit import MATCH_FIELD, ProvenanceKitEnricher
from pitloom.enrich.provenance_kit._runner import KitRunner
from tests._fake_kit import kit_record, write_fake_kit

from .test_kit_folder import NOTHING, folder_of, index_of, model_of, not_loaded

pytestmark = pytest.mark.platform  # processes, paths, file names

_BASE = "distilbert/distilgpt2"


def _enriched(
    folder: Path, kit_dir: Path, names: tuple[str, ...], scenario: str = "report"
) -> dict[str, AiModelMetadata]:
    """Each model *names* of *folder*, enriched with one runner of a fake
    kit of *scenario*, each declaring the base :data:`_BASE`."""
    runner = KitRunner.create(
        ProvenanceScanOptions(command=write_fake_kit(kit_dir, scenario)),
        offline=False,
    )
    enricher = ProvenanceKitEnricher(runner)
    models = {name: model_of(name) for name in names}
    for model in models.values():
        model.base_models = [_BASE]
        enricher.enrich(model, model_dir=folder)
    return models


_NOT_SCANNED = (cm.OUTCOME_REFUSED, "tool-not-applicable")


def _outcomes(model: AiModelMetadata) -> list[tuple[str, str | None]]:
    return [(o.outcome, o.reason) for o in model.source_outcome]


def _coded(caplog: pytest.LogCaptureFixture, code: str) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if getattr(r, "pitloom_code", None) == code
    ]


def test_a_folder_scan_is_claimed_of_the_loaded_file_only(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The primary with another weight file and another serialisation
    beside it: one scan and one compare, their claims on
    ``model.safetensors`` alone, each naming that file as its source; each
    other file is said not scanned, gets no claim, and records that."""
    names = ("model.safetensors", "other.safetensors", "model.onnx")
    folder = folder_of(tmp_path / "ft", dict.fromkeys(names))
    models = _enriched(folder, kit_dir, names)
    assert [r["argv"][0] for r in kit_record(kit_dir)] == ["scan", "compare"]
    claimed = {name for name, m in models.items() if MATCH_FIELD in m.provenance}
    assert claimed == {"model.safetensors"}
    entry = models["model.safetensors"].provenance[MATCH_FIELD]
    assert isinstance(entry, ClaimEntry)
    assert {c.source.label for c in entry.claims if c.source} == {"model.safetensors"}
    assert all(
        c.source and c.source.kind == cm.KIND_ARTIFACT_CONTENT for c in entry.claims
    )
    for name in names[1:]:
        assert _outcomes(models[name]) == [_NOT_SCANNED]
        assert not models[name].weight_matches
    assert _coded(caplog, "provenance-scan-no-effect") == [
        "FILE=ft/other.safetensors: not scanned with provenancekit: "
        + not_loaded("model.safetensors of it"),
        "FILE=ft/model.onnx: not scanned with provenancekit: the kit reads "
        "safetensors and PyTorch weights only, not onnx",
    ]


_X = "x.safetensors"


@pytest.mark.parametrize(
    ("files", "why"),
    [
        (
            {"model.safetensors.index.json": index_of("w/part1.safetensors"), _X: None},
            not_loaded("the files model.safetensors.index.json lists"),
        ),
        (
            {"model.safetensors.index.json": index_of("part-1.data"), _X: None},
            not_loaded("the files model.safetensors.index.json lists"),
        ),
        ({_X: None}, NOTHING),
        ({_X: None, "y.safetensors": None}, NOTHING),
    ],
    ids=["index-of-a-subfolder-shard", "index-of-any-name", "other-name", "two"],
)
def test_a_folder_whose_loaded_file_is_none_of_its_models_is_not_run(
    tmp_path: Path,
    kit_dir: Path,
    caplog: pytest.LogCaptureFixture,
    files: dict[str, bytes | None],
    why: str,
) -> None:
    """No kit run, no claim, one outcome and one coded ``WARNING:`` per
    model saying why (the reviewer's ``f_idx_sub``, ``f_idx_odd`` and
    ``f_other``)."""
    folder = folder_of(tmp_path / "ft", files)
    names = tuple(name for name in files if not name.endswith(".json"))
    models = _enriched(folder, kit_dir, names)
    assert kit_record(kit_dir) == []
    for model in models.values():
        assert MATCH_FIELD not in model.provenance
        assert _outcomes(model) == [_NOT_SCANNED]
    assert _coded(caplog, "provenance-scan-no-effect") == [
        f"FILE=ft/{name}: not scanned with provenancekit: {why}" for name in names
    ]
    assert all(r.levelname == "WARNING" for r in caplog.records)


def test_a_report_of_no_weight_signals_gives_no_claim_and_no_compare(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``has_weight_signals`` false: the kit computed no weight signals,
    so its matches say nothing of the file: no claim, no ``no-match``, a coded
    ``WARNING:``, the outcome ``inconclusive``, reason ``no-weight-signals``
    (owner ruling 2026-12-21), and the compare is not run."""
    folder = folder_of(tmp_path / "ft", {"model.safetensors": None})
    models = _enriched(folder, kit_dir, ("model.safetensors",), "noweights")
    model = models["model.safetensors"]
    assert [r["argv"][0] for r in kit_record(kit_dir)] == ["scan"]
    assert MATCH_FIELD not in model.provenance and not model.weight_matches
    (outcome,) = model.source_outcome
    assert (outcome.outcome, outcome.reason, outcome.note) == (
        cm.OUTCOME_INCONCLUSIVE,
        NO_CLAIM_NO_WEIGHT_SIGNALS,
        "cisco-ai-provenance-kit scan: no weight signals",
    )
    assert _coded(caplog, "provenance-scan-unusable") == [
        f"FILE=provenancekit scan {folder}: its report says it computed no "
        "weight signals for the model; no match read"
    ]


def test_a_config_conflict_is_said_only_of_the_file_a_run_is_of(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The folder's ``config.json`` disagrees with the weights loaded: said
    of ``model.safetensors``, never of the file beside it."""
    names = ("model.safetensors", "other.safetensors")
    folder = folder_of(tmp_path / "ft", dict.fromkeys(names))
    _enriched(folder, kit_dir, names, "inconsistent")
    said = _coded(caplog, "model-config-conflict")
    assert said and all(line.startswith("FILE=ft/model.safetensors:") for line in said)


def test_a_config_naming_other_weights_starts_no_kit(
    tmp_path: Path, kit_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``transformers_weights`` naming another file: the kit's fall back
    may load it, so no run, no claim, one outcome and one line saying why."""
    folder = folder_of(tmp_path / "ft", {"model.safetensors": None})
    (folder / "config.json").write_bytes(
        b'{"model_type": "phi", "transformers_weights": "other.safetensors"}'
    )
    models = _enriched(folder, kit_dir, ("model.safetensors",))
    assert kit_record(kit_dir) == []
    assert _outcomes(models["model.safetensors"]) == [_NOT_SCANNED]
    assert _coded(caplog, "provenance-scan-no-effect") == [
        "FILE=ft/model.safetensors: not scanned with provenancekit: its "
        "config.json names another weights file (transformers_weights), which "
        "the kit may load instead"
    ]
