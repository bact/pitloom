# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Tests for _loom_caller stack frame inspection and loom SDK helper functions.

See also:
- :mod:`tests.core.test_loom` for loom context manager and decorator basics.
- :mod:`tests.core.test_loom_registry` for ID registry integration.
"""

from __future__ import annotations

import collections
import json
import logging
import os
import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import patch

import pytest

from pitloom import _loom_caller, loom
from pitloom._loom_claims import LoomCaller
from pitloom.logging_config import CODE_ATTR
from tests.registry_helpers import make_registry

# A POSIX system lets a process keep a current directory that was removed.
_POSIX = sys.platform != "win32"


def test_loom_functions_raise_runtime_error_without_active_run() -> None:
    """All module-level loom functions raise RuntimeError when no active run exists."""
    with pytest.raises(RuntimeError, match="No active loom.run"):
        loom.set_model("model-a")

    with pytest.raises(RuntimeError, match="No active loom.run"):
        loom.use_model("model-b")

    with pytest.raises(RuntimeError, match="No active loom.run"):
        loom.set_model_hyperparameters({"lr": "0.01"})

    with pytest.raises(RuntimeError, match="No active loom.run"):
        loom.add_dataset("data.txt")

    with pytest.raises(RuntimeError, match="No active loom.run"):
        loom.add_validation_dataset("valid.txt")

    with pytest.raises(RuntimeError, match="No active loom.run"):
        loom.add_input_dataset("input.txt")

    with pytest.raises(RuntimeError, match="No active loom.run"):
        loom.add_output_dataset("output.txt")


def test_loom_module_level_helpers_inside_active_run() -> None:
    """Module-level loom functions work correctly inside an active run context."""
    with tempfile.TemporaryDirectory() as tmpdir:
        output_file = Path(tmpdir) / "module_helpers_frag.spdx3.json"

        with loom.run(output_file):
            loom.use_model("pretrained-bert", model_type="Transformer")
            loom.set_model_hyperparameters({"epochs": "3", "batch_size": "32"})
            loom.add_input_dataset("raw_corpus.txt", dataset_type="text")
            loom.add_output_dataset(
                "tokenized.bin",
                dataset_type="other",
                data_preprocessing=["tokenization", "subword"],
                input_datasets=["raw_corpus.txt"],
            )

        assert output_file.exists()
        with open(output_file, encoding="utf-8") as f:
            data = json.load(f)

        graph = data["@graph"]
        assert any(e.get("name") == "pretrained-bert" for e in graph)
        assert any(e.get("name") == "raw_corpus.txt" for e in graph)
        assert any(e.get("name") == "tokenized.bin" for e in graph)


def test_loom_nested_runs_restore_previous_run() -> None:
    """Exiting an inner loom.run restores the outer active run."""
    with tempfile.TemporaryDirectory() as tmpdir:
        outer_file = Path(tmpdir) / "outer.spdx3.json"
        inner_file = Path(tmpdir) / "inner.spdx3.json"

        with loom.run(outer_file) as outer_run:
            # pylint: disable=protected-access
            loom.set_model("outer-model")

            with loom.run(inner_file) as inner_run:
                assert loom._active_run is inner_run
                loom.set_model("inner-model")

            assert loom._active_run is outer_run
            loom.add_dataset("outer_data.txt")

        assert outer_file.exists()
        assert inner_file.exists()


def test_caller_module_level_and_external_path(tmp_path: Path) -> None:
    """_get_caller names '<module>', and a file outside cwd by its name."""
    fake_frame = collections.namedtuple(
        "fake_frame", ["filename", "function", "lineno"]
    )
    outside_dir = tmp_path / "outside" / "scripts"

    # Frame with function == '<module>' and path outside cwd
    frame = fake_frame(
        filename=str(outside_dir / "train_script.py"),
        function="<module>",
        lineno=10,
    )
    with patch("pitloom._loom_caller.inspect.stack", return_value=[frame]):
        # pylint: disable=protected-access
        found = _loom_caller._get_caller()
        assert found == LoomCaller("train_script.py", "<module>")

    # Frame with a named function outside cwd
    frame2 = fake_frame(
        filename=str(outside_dir / "eval_script.py"),
        function="evaluate",
        lineno=25,
    )
    with patch("pitloom._loom_caller.inspect.stack", return_value=[frame2]):
        # pylint: disable=protected-access
        found2 = _loom_caller._get_caller()
        assert found2 == LoomCaller("eval_script.py", "evaluate")


def test_caller_all_frames_skipped_is_said_and_gives_none(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """With every frame of the stack in a file named as a loom module (a
    script called ``loom.py``), no caller is found: said, never a stand-in
    label."""
    fake_frame = collections.namedtuple("fake_frame", ["filename"])
    frames = [fake_frame(filename="loom.py"), fake_frame(filename="_loom_caller.py")]
    with patch("pitloom._loom_caller.inspect.stack", return_value=frames):
        # pylint: disable=protected-access
        assert _loom_caller._get_caller() is None
    (said,) = caplog.records
    assert said.levelno == logging.WARNING
    assert getattr(said, CODE_ATTR) == "caller-info-unreadable"


_RUNNER = str(Path(tempfile.gettempdir(), "lib", "runpy.py"))


def _runpy(file: str | None) -> types.ModuleType:
    module = types.ModuleType("runpy")
    if file is not None:
        module.__file__ = file
    return module


@pytest.mark.parametrize(
    ("runpy", "frame"),
    [(_runpy(_RUNNER), _RUNNER), (_runpy(None), "<frozen runpy>")],
    ids=["file", "frozen"],
)
def test_the_search_for_the_caller_ends_at_the_interpreters_own_code(
    runpy: types.ModuleType, frame: str, tmp_path: Path
) -> None:
    """The runner of ``python -m`` and the import system: neither is the
    caller or the script, nor is a file below, which only started or
    imported the one above."""
    fake_frame = collections.namedtuple("fake_frame", ["filename", "function"])
    script = tmp_path / "driver.py"
    script.write_bytes(b"")
    below = fake_frame(str(script), "main")
    frames = [fake_frame("loom.py", "f"), fake_frame(frame, "_run_code"), below]
    # pylint: disable=protected-access
    with patch.dict(sys.modules, {"runpy": runpy}):
        with patch("pitloom._loom_caller.inspect.stack", return_value=frames):
            assert _loom_caller._get_caller() is None
            assert _loom_caller._get_caller_script_path() is None


def test_caller_script_path_all_frames_skipped_returns_none() -> None:
    """_get_caller_script_path falls through to None when every frame on the
    stack belongs to the loom/caller modules themselves (never a match)."""
    fake_frame = collections.namedtuple("fake_frame", ["filename"])
    frames = [
        fake_frame(filename="loom.py"),
        fake_frame(filename="_loom_active_run.py"),
    ]
    with patch("pitloom._loom_caller.inspect.stack", return_value=frames):
        # pylint: disable=protected-access
        assert _loom_caller._get_caller_script_path() is None


def test_caller_script_path_edge_cases(tmp_path: Path) -> None:
    """_get_caller_script_path handles repl frames, missing files, and outside cwd."""
    fake_frame = collections.namedtuple("fake_frame", ["filename"])

    # 1. Filename starts with '<' (REPL / stdin)
    repl_frame = fake_frame(filename="<stdin>")
    with patch("pitloom._loom_caller.inspect.stack", return_value=[repl_frame]):
        # pylint: disable=protected-access
        assert _loom_caller._get_caller_script_path() is None

    # 2. Filename does not exist on disk
    nonexistent = fake_frame(filename=str(tmp_path / "nonexistent_dummy_file_12345.py"))
    with patch("pitloom._loom_caller.inspect.stack", return_value=[nonexistent]):
        # pylint: disable=protected-access
        assert _loom_caller._get_caller_script_path() is None

    # 3. Existing file outside cwd
    with tempfile.NamedTemporaryFile(suffix=".py") as f:
        ext_frame = fake_frame(filename=f.name)
        with patch("pitloom._loom_caller.inspect.stack", return_value=[ext_frame]):
            # pylint: disable=protected-access
            result = _loom_caller._get_caller_script_path()
            assert result is not None
            assert Path(result).name == Path(f.name).name

    # 4. Exception in inspect.stack
    with patch("pitloom._loom_caller.inspect.stack", side_effect=RuntimeError("fail")):
        # pylint: disable=protected-access
        assert _loom_caller._get_caller_script_path() is None


def test_caller_info_warns_once_then_downgrades_to_debug(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A persistent inspect.stack() failure (e.g. a sandboxed interpreter)
    logs WARNING once per process, then DEBUG on every later call --
    prevents a per-loom-call check from spamming stderr in a training
    loop where the underlying condition never clears. The autouse
    `_reset_warn_once_state` fixture (tests/conftest.py) clears warn_once's
    dedup state before this test runs, so it's isolated from any earlier
    test's warn_once() calls."""
    with patch("pitloom._loom_caller.inspect.stack", side_effect=RuntimeError("fail")):
        with caplog.at_level(logging.DEBUG, logger="pitloom.loom"):
            # pylint: disable=protected-access
            _loom_caller._get_caller()
            _loom_caller._get_caller()

    matching = [r for r in caplog.records if "caller info not determined" in r.message]
    assert len(matching) == 2
    assert matching[0].levelname == "WARNING"
    assert matching[1].levelname == "DEBUG"


def test_active_run_set_model_registry_type_mismatch_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """ActiveRun.set_model logs warning when an entity has a different type."""
    with tempfile.TemporaryDirectory() as tmpdir:
        output_file = Path(tmpdir) / "type_mismatch.spdx3.json"
        registry = make_registry(
            {
                # Different from ai_AIPackage
                ("software_Package", "my_model"): (
                    "https://spdx.org/spdxdocs/doc/test-Package-1",
                    None,
                )
            },
            namespace="https://spdx.org/spdxdocs/test",
        )
        with caplog.at_level(logging.WARNING, logger="pitloom.loom"):
            with loom.run(output_file, id_registry=registry) as run:
                run.set_model("my_model")

            assert any(
                "is held under another type" in r.message for r in caplog.records
            )


def test_active_run_resolve_input_ids_missing_dataset_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """ActiveRun logs warning when output references undeclared input dataset."""
    with tempfile.TemporaryDirectory() as tmpdir:
        output_file = Path(tmpdir) / "missing_input_ds.spdx3.json"
        with caplog.at_level(logging.WARNING, logger="pitloom.loom"):
            with loom.run(output_file) as run:
                run.add_input_dataset("input_a.txt")
                run.add_output_dataset(
                    "output_b.txt",
                    input_datasets=["nonexistent_input.txt"],
                )

            assert any(
                "names input_datasets='nonexistent_input.txt', which no "
                "add_input_dataset of this run declared" in r.message
                for r in caplog.records
            )


def test_active_run_no_inputs_output_naming_input_warns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An output naming an input is reported when the run declares no input."""
    with tempfile.TemporaryDirectory() as tmpdir:
        output_file = Path(tmpdir) / "no_input_ds.spdx3.json"
        with caplog.at_level(logging.WARNING, logger="pitloom.loom"):
            with loom.run(output_file) as run:
                run.add_output_dataset("output_b.txt", input_datasets=["gone.txt"])
            assert (
                sum(
                    "names input_datasets='gone.txt'" in r.message
                    for r in caplog.records
                )
                == 1
            )
    caplog.clear()
    with tempfile.TemporaryDirectory() as tmpdir:
        with caplog.at_level(logging.WARNING, logger="pitloom.loom"):
            with loom.run(Path(tmpdir) / "plain.spdx3.json") as run:
                run.add_output_dataset("output_b.txt")
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


@pytest.mark.skipif(not _POSIX, reason="a removed current directory is POSIX only")
def test_cwd_relative_label_with_current_directory_removed(tmp_path: Path) -> None:
    """A current directory gone leaves the bare name as label, not an error."""
    gone = tmp_path / "gone"
    gone.mkdir()
    previous = os.getcwd()
    os.chdir(gone)
    try:
        gone.rmdir()
        with pytest.raises(OSError):
            os.getcwd()
        assert _loom_caller.cwd_relative_label("sub/data.csv") == "data.csv"
        assert _loom_caller.cwd_relative_label("../up/data.csv") == "data.csv"
    finally:
        os.chdir(previous)


def test_active_run_use_model_has_data_file_relationship() -> None:
    """ActiveRun.use_model marks model consumed and emits hasDataFile edge."""
    with tempfile.TemporaryDirectory() as tmpdir:
        output_file = Path(tmpdir) / "use_model.spdx3.json"
        with loom.run(output_file) as run:
            run.use_model(
                "inference-bert",
                model_type="Transformer",
                hyperparameters={"temp": "0.7"},
            )

        assert output_file.exists()
        with open(output_file, encoding="utf-8") as f:
            data = json.load(f)

        graph = data["@graph"]
        assert any(e.get("name") == "inference-bert" for e in graph)
        rels = [e for e in graph if "relationshipType" in e]
        assert any(r.get("relationshipType") == "hasDataFile" for r in rels)


def test_active_run_preprocessing_only_without_model() -> None:
    """ActiveRun without a model generates a valid preprocessing fragment."""
    with tempfile.TemporaryDirectory() as tmpdir:
        output_file = Path(tmpdir) / "preprocessing_only.spdx3.json"
        with loom.run(output_file) as run:
            run.add_input_dataset("raw_data.csv")
            run.add_output_dataset(
                "cleaned_data.parquet",
                data_preprocessing=["outlier_removal"],
            )

        assert output_file.exists()
        with open(output_file, encoding="utf-8") as f:
            data = json.load(f)

        graph = data["@graph"]
        assert not any(e.get("type") == "ai_AIPackage" for e in graph)
        assert any(e.get("name") == "raw_data.csv" for e in graph)
        assert any(e.get("name") == "cleaned_data.parquet" for e in graph)


def test_active_run_set_model_hyperparameters_without_model_raises() -> None:
    """ActiveRun.set_model_hyperparameters raises when no model is set."""
    with tempfile.TemporaryDirectory() as tmpdir:
        output_file = Path(tmpdir) / "no_model.spdx3.json"
        with pytest.raises(RuntimeError, match="no model set"):
            with loom.run(output_file) as run:
                run.set_model_hyperparameters({"lr": "0.01"})


def test_active_run_input_only_returns_early_without_script() -> None:
    """ActiveRun with only input dataset (no model/output) generates no script edges."""
    with tempfile.TemporaryDirectory() as tmpdir:
        output_file = Path(tmpdir) / "input_only.spdx3.json"
        with loom.run(output_file) as run:
            run.add_input_dataset("input_only.csv")

        assert output_file.exists()
        with open(output_file, encoding="utf-8") as f:
            data = json.load(f)

        graph = data["@graph"]
        assert not any(e.get("type") == "ai_AIPackage" for e in graph)
        assert any(e.get("name") == "input_only.csv" for e in graph)
