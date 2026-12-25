# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A run of the Model Provenance Kit that is not made leaves a source
outcome: a model not scanned, and each cause a declared base model is not
compared for, once per model, in words Pitloom fixes. A run made and not
tied to the model's file leaves none. The kit is a fake
(:mod:`tests._fake_kit`).

See also: :mod:`tests.enrich.provenance_kit.test_enricher_outcomes` (the
runs made, and a base model not cached).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import NoReturn

import pytest

from pitloom import __main__
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.claim import SourceRef
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.enrich.provenance_kit import ProvenanceKitEnricher, _kit_folder
from pitloom.enrich.provenance_kit._runner import KitRunner
from tests._fake_kit import kit_record, write_fake_kit
from tests._provenance_kit import make_hf_folder, scanned_model
from tests._spdx3_validate import assert_spdx3_valid

from .test_kit_folder import folder_of, index_of, model_of

pytestmark = pytest.mark.platform  # processes, paths, file names

_KIT = "cisco-ai-provenance-kit"
_BASE = "distilbert/distilgpt2"
_ATTACKER = "Plain |\x1b[31m /etc/passwd"
_NA = "tool-not-applicable"
_WEIGHTS = "model.safetensors"


def _enrich(
    model: AiModelMetadata,
    kit_dir: Path,
    model_dir: Path | None,
    *bases: str,
    loader: object = None,
    scenario: str = "report",
) -> list[tuple[str, str | None, str | None]]:
    """The source outcomes of *model* after a runner of a fake kit."""
    kit = write_fake_kit(kit_dir, scenario, loader=loader)
    runner = KitRunner.create(ProvenanceScanOptions(command=kit), offline=False)
    model.base_models = list(bases)
    ProvenanceKitEnricher(runner).enrich(model, model_dir=model_dir)
    return [(o.outcome, o.reason, o.note) for o in model.source_outcome]


def _refused(run: str, why: str, reason: str = _NA) -> tuple[str, str, str]:
    return ("refused", reason, f"{_KIT} {run}: {why}")


def _unlisted(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(_path: str) -> NoReturn:
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(_kit_folder, "listdir", refuse)


def _no_letter_case(monkeypatch: pytest.MonkeyPatch) -> None:
    def isfile(path: str) -> bool:
        folder, name = os.path.split(path)
        return any(n.lower() == name.lower() for n in os.listdir(folder))

    monkeypatch.setattr(_kit_folder, "isfile", isfile)


def _unopened(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(_path: str) -> NoReturn:
        raise PermissionError(13, "Zugriff verweigert")

    monkeypatch.setattr(_kit_folder, "open_regular_file", refuse)


_LOADS = "the kit is given the directory and loads {}, not this file"
_INDEX = "model.safetensors.index.json"


@pytest.mark.parametrize(
    ("files", "why", "patch"),
    [
        (
            {_WEIGHTS: None, "adapter_config.json": b"{}"},
            "its directory holds adapter_config.json, whose adapter weights "
            "the kit may load beside the model's",
            None,
        ),
        (
            {_WEIGHTS: None, "config.json": b'{"configuration_files": []}'},
            "its config.json has configuration_files, so the kit may read "
            "transformers_weights from another file and load other weights",
            None,
        ),
        (
            {_WEIGHTS: None, "config.json": b'{"transformers_weights": "../x"}'},
            "its config.json names another weights file "
            "(transformers_weights), which the kit may load instead",
            None,
        ),
        (
            {_WEIGHTS: None, "config.json": b"{"},
            "config.json of its directory cannot be read",
            None,
        ),
        (
            {_WEIGHTS: None, "config.json": b"[]"},
            "config.json of its directory cannot be read",
            None,
        ),
        (
            {_WEIGHTS: None},
            "config.json of its directory cannot be read",
            _unopened,
        ),
        (
            {_INDEX: b"{", "x.safetensors": None},
            f"{_INDEX} of its directory cannot be read",
            None,
        ),
        (
            {_WEIGHTS: None, "x.safetensors": None},
            _LOADS.format(f"{_WEIGHTS} of it"),
            None,
        ),
        (
            {_INDEX: index_of("x.safetensors", "y"), "x.safetensors": None},
            f"the kit loads it with the other shards {_INDEX} lists, as one model",
            None,
        ),
        (
            {"x.safetensors": None},
            "its directory lists no file the kit loads (one named exactly "
            "model.safetensors or pytorch_model.bin, or the shards an index "
            "of that name lists)",
            None,
        ),
        (
            {"MODEL.safetensors": None},
            f"the kit loads {_WEIGHTS} of its directory, spelled otherwise in "
            "the directory, so which file it opened cannot be told",
            _no_letter_case,
        ),
        (
            {_WEIGHTS: None},
            "its directory cannot be listed, so the file the kit loads cannot be told",
            _unlisted,
        ),
    ],
    ids=[
        "adapter",
        "configuration-files",
        "other-weights",
        "config-not-json",
        "config-no-object",
        "config-unopened",
        "index-unread",
        "not-loaded",
        "sharded",
        "none-loaded",
        "spelled",
        "unlisted",
    ],
)
def test_a_folder_not_scanned_is_refused(
    tmp_path: Path,
    kit_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    files: dict[str, bytes | None],
    why: str,
    patch: Callable[[pytest.MonkeyPatch], None] | None,
) -> None:
    """One outcome, of the scan, its note with no text of the system's; no
    compare of its own, and the kit is not started."""
    folder = folder_of(tmp_path / "ft", files)
    if patch is not None:
        patch(monkeypatch)
    name = "x.safetensors" if "x.safetensors" in files else _WEIGHTS
    found = _enrich(model_of(name), kit_dir, folder, _BASE)
    assert found == [_refused("scan", why)]
    assert not kit_record(kit_dir)


@pytest.mark.parametrize(
    ("fmt", "has_folder", "why"),
    [
        (
            AiModelFormat.ONNX,
            True,
            "the kit reads safetensors and PyTorch weights only, not onnx",
        ),
        (
            AiModelFormat.GGUF,
            True,
            "the kit reads safetensors and PyTorch weights only, not gguf",
        ),
        (
            AiModelFormat.SAFETENSORS,
            True,
            "no config.json beside the model file (the kit reads a Hugging "
            "Face-style directory)",
        ),
        (
            AiModelFormat.SAFETENSORS,
            False,
            "it has no local directory (the kit reads a model directory)",
        ),
    ],
    ids=["onnx", "gguf", "no-config", "no-folder"],
)
def test_a_model_the_kit_cannot_read_is_refused(
    tmp_path: Path, kit_dir: Path, fmt: AiModelFormat, has_folder: bool, why: str
) -> None:
    model = scanned_model(fmt=fmt, file_name="m.bin")
    found = _enrich(model, kit_dir, tmp_path if has_folder else None, _BASE)
    assert found == [_refused("scan", why)]
    (source,) = [o.source for o in model.source_outcome]
    assert (source.label, source.kind) == ("m.bin", "artifact-content")


@pytest.mark.skipif(sys.platform == "win32", reason="a name ending in a space")
def test_a_path_ending_in_white_space_is_refused(tmp_path: Path, kit_dir: Path) -> None:
    folder = folder_of(tmp_path / "ft ", {_WEIGHTS: None})
    assert _enrich(model_of(_WEIGHTS), kit_dir, folder) == [
        _refused(
            "scan",
            "its directory's path starts or ends with white space, which the "
            "kit strips from the path it is given",
        )
    ]


_NOT_ID = "a declared base model is not a Hugging Face model id"
_REVISION = (
    "a declared base model is a Hugging Face model at a revision other than "
    "main, which the kit does not compare with"
)
_ONE = (
    "the kit compares with one base model; another declared base model is not compared"
)


@pytest.mark.parametrize(
    ("bases", "expected"),
    [
        ((_ATTACKER,), [_NOT_ID]),
        ((_ATTACKER, "Another Name"), [_NOT_ID]),
        (("org/a@v1",), [_REVISION]),
        ((_BASE, "org/two", "org/three"), [_ONE]),
        (("Plain Name", "org/a@v1", _BASE, "org/two"), [_NOT_ID, _REVISION, _ONE]),
        ((_BASE,), []),
    ],
    ids=["no-id", "two-no-ids", "revision", "later-bases", "each-once", "compared"],
)
def test_each_cause_a_base_is_not_compared_for_is_one_outcome(
    tmp_path: Path, kit_dir: Path, bases: tuple[str, ...], expected: list[str]
) -> None:
    folder = make_hf_folder(tmp_path / "ft")
    found = _enrich(model_of(_WEIGHTS), kit_dir, folder, *bases)
    assert found == [_refused("compare", why) for why in expected]


def test_an_endpoint_not_used_refuses_the_compare_by_its_address(
    tmp_path: Path, kit_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HF_ENDPOINT", "http://user:secret@hub.invalid")
    folder = make_hf_folder(tmp_path / "ft")
    found = _enrich(model_of(_WEIGHTS), kit_dir, folder, _BASE, "org/two", "Plain Name")
    assert found == [
        _refused("compare", "HF_ENDPOINT is not used", "address-refused"),
        _refused("compare", _NOT_ID),
    ]


def test_a_base_not_cached_leaves_the_others_their_own_outcome(
    tmp_path: Path, kit_dir: Path, hub_cache: Path
) -> None:
    assert not hub_cache.exists()
    folder = make_hf_folder(tmp_path / "ft")
    found = _enrich(model_of(_WEIGHTS), kit_dir, folder, _BASE, "org/two")
    assert found == [
        _refused(
            "compare", f"{_BASE} not in the local Hugging Face cache", "not-cached"
        ),
        _refused("compare", _ONE),
    ]


def test_no_weight_signals_still_records_the_base_not_compared(
    tmp_path: Path, kit_dir: Path
) -> None:
    folder = make_hf_folder(tmp_path / "ft")
    found = _enrich(
        model_of(_WEIGHTS), kit_dir, folder, _BASE, "Plain Name", scenario="noweights"
    )
    assert [f[1] for f in found] == ["no-weight-signals", _NA]
    assert found[1] == _refused("compare", _NOT_ID)


def test_a_scan_not_tied_to_its_file_records_no_outcome_of_it(
    tmp_path: Path, kit_dir: Path
) -> None:
    """Kit ruling 7: neither that run nor the compare it stops; a base
    that would not be compared anyway keeps its outcome."""
    files = {_WEIGHTS: None, "pytorch_model.bin": b"w"}
    folder = folder_of(tmp_path / "ft", files)
    found = _enrich(model_of(_WEIGHTS), kit_dir, folder, _BASE, "Plain Name")
    assert [r["argv"][0] for r in kit_record(kit_dir)] == ["scan"]
    assert found == [_refused("compare", _NOT_ID)]


def test_a_cli_sbom_records_the_run_not_made_the_same_each_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("safetensors")
    kit = write_fake_kit(tmp_path / "kit")
    folder = make_hf_folder(tmp_path / "ft")
    (folder / "adapter_config.json").write_bytes(b"{}")
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    written = []
    for name in ("one.json", "two.json"):
        out = tmp_path / name
        argv = ["loom", "model", str(folder / _WEIGHTS), "-o", str(out)]
        argv += ["--provenance-scan", "--provenance-kit-command", str(kit)]
        monkeypatch.setattr(sys, "argv", argv)
        assert __main__.main() == 0
        written.append(out.read_bytes())
    assert written[0] == written[1]
    text = written[0].decode("utf-8")
    assert "Reason: tool-not-applicable | Reason-Class: unable | Note: " in text
    assert str(tmp_path) not in text
    assert_spdx3_valid(tmp_path / "one.json")


def test_a_not_run_outcome_names_the_file_as_its_read_did(tmp_path: Path) -> None:
    """The source is the file's label, container and listing, not its name."""
    model = scanned_model(fmt=AiModelFormat.GGUF, file_name="model.gguf")
    info = model.format_info
    info.source_label = "models/model.gguf"
    info.container = "a.whl"
    info.source_listed = "Model.gguf"
    _enrich(model, tmp_path / "kit", tmp_path)
    assert [o.source for o in model.source_outcome] == [
        SourceRef(
            label="models/model.gguf",
            kind="artifact-content",
            container="a.whl",
            listed="Model.gguf",
        )
    ]
