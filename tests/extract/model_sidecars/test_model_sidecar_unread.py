# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model whose own read gave nothing takes the facts of the files beside
it, and lists them, only when its source outcome leaves the model file
sound: no reader for its format, a reader not run, a library not installed.
A read that failed or was refused over a limit takes nothing.

See also: tests/extract/model_sidecars/test_model_sidecar_facts.py (the
facts) and test_model_sidecar_surfaces.py (each surface).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import errno
import json
import logging
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from pitloom.assemble import generate_model_sbom, generate_project_sbom
from pitloom.core import claim as cm
from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.claim.outcome_names import REASON_SOURCE_MALFORMED
from pitloom.core.optional_libraries import import_failed, missing
from pitloom.extract import _model_file_read
from pitloom.extract._model_named import read_model_directory, read_model_file
from pitloom.extract._model_sidecar_facts import SOUND_UNREAD, unread_file_is_sound
from pitloom.extract.ai_model.formats import UnsupportedVersion
from pitloom.extract.ai_model.limits import (
    ModelLimitExceeded,
    ModelOverCap,
    ScanBudgetExceeded,
)
from pitloom.extract.ai_model.reader_requirements import REQUIREMENTS
from pitloom.extract.scan_candidates import ReaderGate
from pitloom.extract.scanner import read_model_candidate
from pitloom.extract.scanner_project import local_model_candidate
from pitloom.messages.files import Cap
from pitloom.messages.models import LIMIT_ZIP_MALFORMED, LIMIT_ZIP_UNCHECKABLE
from tests._model_fixtures import (
    HF_FOLDER_SIDECARS,
    copy_directory_fixture,
    make_hf_model_folder,
    unread_files,
    write_model_project,
)
from tests._spdx3_validate import assert_spdx3_valid

pytestmark = pytest.mark.platform

_FMT = AiModelFormat.SAFETENSORS
_LIBRARY = REQUIREMENTS[_FMT]


def _outcome(outcome: cm.Outcome, reason: str) -> cm.SourceOutcome:
    source = cm.SourceRef(label="m", kind=cm.KIND_ARTIFACT_CONTENT)
    return cm.SourceOutcome(source=source, outcome=outcome, reason=reason)


def test_the_rule_names_the_sound_outcomes_of_every_one_there_is() -> None:
    """Over the whole vocabulary, so a word added is on the unsound side
    until someone rules on it."""
    sound = {
        (outcome, reason)
        for outcome in cm.OUTCOMES
        for reason in (*cm.REASONS, cm.REASON_ENTRY_UNSUPPORTED)
        if unread_file_is_sound([_outcome(outcome, reason)])
    }
    assert sound == SOUND_UNREAD
    assert sound == {
        ("failed", "no-reader"),
        ("refused", "reader-not-run"),
        ("failed", "tool-missing"),
        ("failed", "lfs-pointer"),  # a model directory's model file
    }


def test_no_outcome_or_one_of_two_does_not_say_the_file_is_sound() -> None:
    sound = _outcome(cm.OUTCOME_REFUSED, cm.REASON_READER_NOT_RUN)
    broken = _outcome(cm.OUTCOME_FAILED, REASON_SOURCE_MALFORMED)
    assert not unread_file_is_sound([])
    assert unread_file_is_sound([sound, sound])
    assert not unread_file_is_sound([sound, broken])
    assert not unread_file_is_sound([broken, sound])


def _read(folder: Path, *, gated: bool = False, listed: bool = True) -> AiModelMetadata:
    gate = ReaderGate(frozenset({_FMT}), lambda _: True) if gated else None
    path = folder / "model.safetensors"
    return read_model_candidate(local_model_candidate(path, gate=gate), listed=listed)


def _raising(monkeypatch: pytest.MonkeyPatch, exc: BaseException) -> None:
    """The model's own read raises *exc*."""

    def read(*_: Any, **__: Any) -> Any:
        raise exc

    monkeypatch.setattr(_model_file_read, "read_ai_model", read)


def _library_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(_: AiModelFormat) -> None:
        raise missing(_LIBRARY)

    monkeypatch.setattr(_model_file_read, "require_library", refuse)


_Case = Callable[[pytest.MonkeyPatch], None]
_SOUND: dict[str, tuple[_Case, bool, str]] = {
    "gated": (lambda _: None, True, "refused/reader-not-run"),
    "library-missing": (_library_missing, False, "failed/tool-missing"),
    "library-missing-in-the-reader": (
        lambda mp: _raising(mp, missing(_LIBRARY)),
        False,
        "failed/tool-missing",
    ),
}
_UNSOUND: dict[str, tuple[Exception, str | None]] = {
    "malformed": (ValueError("broken"), "failed/source-malformed"),
    "library-broken": (
        import_failed(_LIBRARY, ImportError("symbol not found")),
        "failed/tool-incompatible",
    ),
    "unreadable": (
        PermissionError(errno.EACCES, "denied"),
        "failed/file-unreadable",
    ),
    "unknown-version": (UnsupportedVersion("v9"), "failed/format-unsupported"),
    "bound": (
        ModelLimitExceeded(LIMIT_ZIP_MALFORMED, fault=REASON_SOURCE_MALFORMED),
        "failed/source-malformed",
    ),
    "uncheckable": (
        ModelLimitExceeded(
            LIMIT_ZIP_UNCHECKABLE, fault=cm.REASON_TOOL_INCOMPATIBLE, tool="zipfile"
        ),
        "failed/tool-incompatible",
    ),
    "over-cap": (
        ModelOverCap(Cap(8, "byte", "header")),
        "refused/over-reader-model-limit",
    ),
    "budget-spent": (ScanBudgetExceeded(), None),
}


def _said_of_the_model(meta: AiModelMetadata) -> list[str]:
    return [f"{o.outcome}/{o.reason}" for o in meta.source_outcome]


@pytest.mark.parametrize("case", sorted(_SOUND))
def test_a_sound_model_file_not_read_takes_the_folder_s_facts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    folder = make_hf_model_folder(tmp_path / "hf")
    prepare, gated, outcome = _SOUND[case]
    prepare(monkeypatch)
    meta = _read(folder, gated=gated)
    assert _said_of_the_model(meta) == [outcome]
    assert (meta.type_of_model, meta.architecture) == ("gpt2", "GPT2LMHeadModel")
    assert meta.hyperparameters["vocab_size"] == 50257
    assert meta.properties == {
        "loader_model_type": "gpt2",
        "tokenizer_class": "GPT2Tokenizer",
        "tokenizer_max_length": "1024",
        "tokenizer_vocabulary_size": "14",
    }
    # each is a claim of the file beside it, never of the model file
    filled = {k: v for k, v in meta.provenance.items() if not k.startswith("format")}
    assert filled and all("Kind: companion-file" in v for v in filled.values())
    assert [f.name for f in meta.member_files] == sorted(HF_FOLDER_SIDECARS)


@pytest.mark.parametrize("case", sorted(_UNSOUND))
def test_a_failed_or_refused_read_takes_nothing_of_the_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    folder = make_hf_model_folder(tmp_path / "hf")
    assert _read(folder).type_of_model == "gpt2"  # not vacuous: read, it does
    exc, outcome = _UNSOUND[case]
    _raising(monkeypatch, exc)
    # a file beside it that would be warned of, were it read
    (folder / "config.json").write_bytes(b"{")
    meta = _read(folder)
    assert _said_of_the_model(meta) == ([] if outcome is None else [outcome])
    assert meta.type_of_model is None and not meta.hyperparameters
    assert not meta.properties and not meta.member_files
    assert not any("companion-file" in v for v in meta.provenance.values())


def test_a_broken_file_beside_a_sound_model_adds_its_own_outcome(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The model's outcome decides once, before the folder is read."""
    folder = make_hf_model_folder(tmp_path / "hf")
    (folder / "config.json").write_bytes(b"{")
    _library_missing(monkeypatch)
    meta = _read(folder)
    assert _said_of_the_model(meta) == [
        "failed/tool-missing",
        "failed/source-malformed",
    ]
    assert meta.type_of_model is None
    assert meta.properties["tokenizer_class"] == "GPT2Tokenizer"


def test_a_caller_that_lists_no_file_reads_none_beside_a_sound_model(
    tmp_path: Path,
) -> None:
    meta = _read(make_hf_model_folder(tmp_path / "hf"), gated=True, listed=False)
    assert meta.type_of_model is None and not meta.member_files


def test_the_text_a_sound_model_takes_is_settled(tmp_path: Path) -> None:
    folder = make_hf_model_folder(tmp_path / "hf")
    (folder / "config.json").write_text('{"model_type": "a\\ud800"}', "ascii")
    kept = _read(folder, gated=True).type_of_model
    assert kept is not None and kept.startswith("a") and "\ud800" not in kept


@pytest.mark.parametrize(
    ("route", "outcome"),
    [
        ("read", "partial/over-reader-field-limit"),
        ("gated", "refused/reader-not-run"),
        ("no-reader-file", "failed/no-reader"),
        ("directory", "failed/no-reader"),
    ],
)
def test_a_list_from_the_folder_is_cut_on_a_model_read_or_not(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, route: str, outcome: str
) -> None:
    folder = make_hf_model_folder(tmp_path / "hf")
    model = folder / "model.safetensors"
    if route == "no-reader-file":
        model.unlink()
        [(name, source)] = unread_files(AiModelFormat.FLAX).items()
        model = shutil.copyfile(source, folder / name)
    elif route == "directory":
        model.unlink()
        model = copy_directory_fixture(AiModelFormat.TF_SAVEDMODEL, folder)
    config = {"num_attention_heads": list(range(1001)), "hidden_size": [64, 32]}
    (folder / "config.json").write_text(json.dumps(config), "utf-8")
    with caplog.at_level(logging.WARNING, logger="pitloom"):
        if route == "directory":
            meta = read_model_directory(model)
        elif route == "no-reader-file":
            meta = read_model_file(model)
        else:
            meta = _read(folder, gated=route == "gated")
    assert meta.hyperparameters["num_attention_heads"] == list(range(1000))
    assert meta.hyperparameters["hidden_size"] == [64, 32]
    claims = meta.provenance
    assert "Change: cut" in claims["hyperparameter.num_attention_heads"]
    assert (
        "Location: #/num_attention_heads"
        in claims["hyperparameter.num_attention_heads"]
    )
    assert "Change: cut" not in claims["hyperparameter.hidden_size"]
    said = [r.getMessage() for r in caplog.records]
    assert sum("the first 1000 kept in hyperparameters" in line for line in said) == 1
    assert _said_of_the_model(meta) == [outcome]


@pytest.mark.parametrize("surface", ["model", "project"])
def test_a_list_is_written_as_one_entry(tmp_path: Path, surface: str) -> None:
    project = write_model_project(tmp_path / "proj", [])
    folder = make_hf_model_folder(project / "demo" / "hf")
    config = {"num_attention_heads": [1, 2, 5, 8], "head_dim": []}
    (folder / "config.json").write_text(json.dumps(config), "utf-8")
    out = tmp_path / "out.spdx3.json"
    if surface == "model":
        generate_model_sbom(folder / "model.safetensors", output_path=out)
    else:
        generate_project_sbom(project, output_path=out, offline=True)
    graph = json.loads(out.read_text(encoding="utf-8"))["@graph"]
    [package] = [e for e in graph if e["type"] == "ai_AIPackage"]
    entries = {e["key"]: e["value"] for e in package["ai_hyperparameter"]}
    assert entries["num_attention_heads"] == "[1, 2, 5, 8]"  # as the Hub route's
    assert "head_dim" not in entries
    assert_spdx3_valid(out)


@pytest.mark.parametrize("surface", ["model", "project"])
def test_the_sbom_of_a_model_whose_library_is_missing_is_valid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, surface: str
) -> None:
    _library_missing(monkeypatch)
    out = tmp_path / "out.spdx3.json"
    if surface == "model":
        folder = make_hf_model_folder(tmp_path / "hf")
        generate_model_sbom(folder / "model.safetensors", output_path=out)
    else:
        project = write_model_project(tmp_path / "proj", [])
        make_hf_model_folder(project / "demo" / "hf")
        generate_project_sbom(project, output_path=out, offline=True)
    text = out.read_text(encoding="utf-8")
    [package] = [e for e in json.loads(text)["@graph"] if e["type"] == "ai_AIPackage"]
    assert package["ai_typeOfModel"] == ["gpt2", "GPT2LMHeadModel"]
    assert "Outcome: failed | Reason: tool-missing" in text
    assert text.count('"hasMetadata"') == 1
    assert_spdx3_valid(out)
