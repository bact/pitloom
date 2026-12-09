# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every outcome case of the content sweep
(``scripts/content_sweep/_cs_outcome_cases.py``), read in process: the
source outcome each leaves, written out, and the code of its one warning.
One case per fixed limit of the model readers (M: the whole model, F: one
field or part) and per read failure (E), so this is also the literal
record of PR 3.4 for each of them.

No case opens the hostile fixtures folder; a limit is lowered through
pytest's ``MonkeyPatch``, which undoes it.

See also: ``test_content_sweep_outcome.py`` (the sweep's own modules),
tests/extract/scanner/test_scanner_limit_outcomes.py (the boundaries).
"""

from __future__ import annotations

import importlib
import importlib.util
import logging
from pathlib import Path
from types import ModuleType

import pytest

from pitloom.core.claim import outcome_string
from pitloom.extract._model_named import read_model_file
from pitloom.extract.ai_model import detect_ai_model_format_from_name
from pitloom.extract.ai_model.reader_requirements import REQUIREMENTS
from pitloom.logging_config import CODE_ATTR

pytestmark = pytest.mark.platform  # model files on disk

_REPO = Path(__file__).resolve().parents[2]
_MODEL = "over-cap/reader-model-limit"
_FIELD = "over-cap/reader-field-limit"
_UNREAD = "model-unreadable"


def _refused(name: str, note: str) -> str:
    return (
        f"Source: {name} | Kind: artifact-content | Outcome: refused | "
        f"Reason: over-reader-model-limit | Note: {note}"
    )


def _partial(name: str, note: str) -> str:
    return (
        f"Source: {name} | Kind: artifact-content | Outcome: partial | "
        f"Reason: over-reader-field-limit | Note: {note}"
    )


def _failed(name: str, reason: str) -> str:
    return (
        f"Source: {name} | Kind: artifact-content | Outcome: failed | Reason: {reason}"
    )


_KERAS = "example-model.keras"
_STORIES = "stories260K.gguf"
_SAFE = "phi-tiny-random.safetensors"
_ZIPFILE = "tool-incompatible | Note: zipfile"
#: Case -> the code of its one warning and its source outcome.
_TABLE: dict[str, tuple[str | None, str | None]] = {
    "M1-safetensors-header": (
        _MODEL,
        _refused(_SAFE, "Safetensors header, limit 10 B"),
    ),
    "M2-npy-header": (
        _MODEL,
        _refused("example-model-v1.npy", ".npy header, limit 10 B"),
    ),
    "M3-archive-member": (_MODEL, _refused(_KERAS, "archive member, limit 16 B")),
    "M4-zip-directory": (_MODEL, _refused(_KERAS, "ZIP central directory, limit 10 B")),
    "M5-zip-entries": (_MODEL, _refused(_KERAS, "ZIP archive, limit 1 entries")),
    "M6-first-pickle": (_MODEL, _refused("raw.pt", "first pickle, limit 16 B")),
    "M7-pickle-opcodes": (
        _MODEL,
        _refused("example-model.pt", "pickle, limit 5 opcodes"),
    ),
    "M8-fasttext-subword": (
        _MODEL,
        _refused("lid.176.ftz", "fastText subword, limit 1 units"),
    ),
    "F1-entries": (
        _FIELD,
        _partial("ggml-vocab-phi-3.gguf", "per field, limit 3 entries"),
    ),
    "F2-name": (_FIELD, _partial("named.gguf", "name, limit 16 characters")),
    "F3-label-bytes-crfsuite": (
        _FIELD,
        _partial("complete.crfsuite", "label, limit 1 B"),
    ),
    "F3-label-bytes-fasttext": (_FIELD, _partial("lid.176.ftz", "label, limit 1 B")),
    "F4-crfsuite-labels": (
        _FIELD,
        _partial("complete.crfsuite", "label count, limit 1 labels"),
    ),
    "F4-crfsuite-labels-chunk": (
        _FIELD,
        _partial("complete.crfsuite", "labels chunk, limit 1 B"),
    ),
    "F5-fasttext-labels": (
        _FIELD,
        _partial("lid.176.ftz", "label count, limit 1 labels"),
    ),
    "F6-onnx-authors": (
        _FIELD,
        _partial("authors.onnx", "model author, limit 2 parts"),
    ),
    "F7-parameter-count": (
        _FIELD,
        _partial(_SAFE, "parameter count, limit 10 elements"),
    ),
    "F8-gguf-datasets": (
        _FIELD,
        _partial("sets.gguf", "GGUF datasets, limit 1 datasets"),
    ),
    "F9-raw-config-object": (
        _FIELD,
        _partial("object.h5", "raw model config, limit 500 characters"),
    ),
    "F9-raw-config-broken": (
        "model-field-unreadable",
        _partial("broken.h5", "raw model config, limit 500 characters"),
    ),
    "F10-gguf-header": (_FIELD, _partial(_STORIES, "GGUF header, limit 120 units")),
    "F10-gguf-skipped": (
        _FIELD,
        _partial(_STORIES, "GGUF skipped element, limit 100 elements"),
    ),
    "F10-gguf-string": (_FIELD, _partial(_STORIES, "GGUF string, limit 20 B")),
    "F10-gguf-strings": (_FIELD, _partial(_STORIES, "GGUF strings, limit 200 B")),
    "E1-gguf-tensors": (_UNREAD, _failed("tensors.gguf", "source-malformed")),
    "E2-gguf-pairs": (_UNREAD, _failed("pairs.gguf", "source-malformed")),
    "E3-gguf-array": (_UNREAD, _failed("array.gguf", "source-malformed")),
    "E4-gguf-version": (_UNREAD, _failed(_STORIES, "format-unsupported")),
    "other-gguf-version-1": (_UNREAD, _failed("version.gguf", "format-unsupported")),
    "E5-zip-end-record-raises": (_UNREAD, _failed(_KERAS, _ZIPFILE)),
    "E6-zip-other-convention": (_UNREAD, _failed(_KERAS, _ZIPFILE)),
    "E7-zip-no-private": (_UNREAD, _failed(_KERAS, _ZIPFILE)),
    "E8-zip-end-record-raises-on-file": (_UNREAD, _failed(_KERAS, _ZIPFILE)),
    "E9-zip-end-record-short": (_UNREAD, _failed(_KERAS, _ZIPFILE)),
    "E10-zip-negative-start": (_UNREAD, _failed(_KERAS, "source-malformed")),
    "E11-zip-bad-header": (_UNREAD, _failed(_KERAS, "source-malformed")),
    "other-safetensors-truncated": (_UNREAD, _failed(_SAFE, "source-malformed")),
    "other-gguf-truncated": (_UNREAD, _failed(_STORIES, "source-malformed")),
    "control-gguf": (None, None),
    "control-keras": (None, None),
    "control-crfsuite": (None, None),
    "control-fasttext": (None, None),
    "control-safetensors": (None, None),
    "control-numpy": (None, None),
    "control-pytorch": (None, None),
}


@pytest.fixture(name="cases")
def cases_fixture(content_sweep: dict[str, ModuleType]) -> ModuleType:
    """The module, loaded as its siblings are (their folder on the path)."""
    assert "_cs_facts" in content_sweep
    return importlib.import_module("_cs_outcome_cases")


def test_the_table_names_every_case_and_every_group(cases: ModuleType) -> None:
    assert set(_TABLE) == set(cases.CASES)
    assert {case.group for case in cases.CASES.values()} == set(cases.GROUPS)


def _made(case: object, folder: Path) -> Path:
    """The case's input, or a skip when the library that writes it (a
    file made by hand) or reads it is not installed."""
    try:
        path: Path = case.make(_REPO, folder)  # type: ignore[attr-defined]
    except ImportError as error:  # h5py, onnx: an optional library
        pytest.skip(f"cannot write the input: {error}")
    needed = REQUIREMENTS.get(detect_ai_model_format_from_name(path.name))
    if needed is not None and importlib.util.find_spec(needed.module) is None:
        pytest.skip(f"{needed.module} is not installed")
    return path


@pytest.mark.parametrize("case_id", sorted(_TABLE))
def test_a_case_leaves_its_one_warning_and_its_one_outcome(
    cases: ModuleType,
    case_id: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A limit or failure case: one warning of the code that means the
    record, and exactly the record; a control: neither."""
    code, expected = _TABLE[case_id]
    case = cases.CASES[case_id]
    path = _made(case, tmp_path)
    case.apply(monkeypatch)
    caplog.set_level(logging.WARNING)
    model = read_model_file(path)
    written = [outcome_string(outcome) for outcome in model.source_outcome]
    assert written == ([] if expected is None else [expected])
    codes = [getattr(record, CODE_ATTR, None) for record in caplog.records]
    assert codes == ([] if code is None else [code])
    # The limit or failure never loses the model: one entry, its format.
    assert model.format_info.file_name == path.name
