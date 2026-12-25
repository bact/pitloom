# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The source outcome of a model file whose read reached a reader's limit
or failed: ``refused`` (a limit on the whole model, with its ``Note``),
``partial`` (a limit on one field or part, one record a file), ``failed``
(the reason by what was raised). One test a boundary: at the limit, one
over.

See also: tests/extract/scanner/test_scanner_source_outcome.py (the gate,
the extract cap, the budget), tests/extract/test_source_outcomes.py (the
rules, one by one).
"""

from __future__ import annotations

import json
import logging
import struct
from pathlib import Path
from unittest import mock

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.claim import (
    ClaimText,
    Outcome,
    SourceOutcome,
    SourceRef,
    outcome_string,
)
from pitloom.core.model_name_cap import MAX_MODEL_NAME_CHARS
from pitloom.core.source_metadata import MAX_MODEL_ENTRIES
from pitloom.extract import _model_file_read
from pitloom.extract._model_named import read_model_file
from pitloom.extract.ai_model import read_ai_model
from pitloom.extract.ai_model._hdf5_warnings import log_model_config_problem
from pitloom.extract.ai_model.formats import UnsupportedVersion
from pitloom.extract.ai_model.hdf5_config import RAW_CONFIG_CHARS, ConfigProblem
from pitloom.extract.ai_model.limits import ModelOverCap
from pitloom.extract.ai_model.safetensors import MAX_SAFETENSORS_HEADER_BYTES
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.logging_config import CODE_ATTR
from pitloom.messages.files import Cap, warn_over_cap
from tests._wheel_models import safetensors_bytes, write_model_wheel

pytestmark = pytest.mark.platform  # wheels and model files on disk

_NAME = "m.safetensors"
_WHEEL = "demo-1.0.0-py3-none-any.whl"
_MEMBER = "demo/sub/m.safetensors"
_FIELD = "over-reader-field-limit"
_MODEL = "over-reader-model-limit"
_NAME_NOTE = f"name, character limit {MAX_MODEL_NAME_CHARS}"
_ENTRIES_NOTE = f"per field, entry limit {MAX_MODEL_ENTRIES}"
_READER_LOG = logging.getLogger("pitloom.extract.ai_model.safetensors")


def _outcome(
    outcome: Outcome,
    reason: str,
    note: str | None = None,
    label: str = _NAME,
    container: str | None = None,
) -> list[SourceOutcome]:
    source = SourceRef(label=label, kind="artifact-content", container=container)
    return [SourceOutcome(source=source, outcome=outcome, reason=reason, note=note)]


def _codes(caplog: pytest.LogCaptureFixture) -> list[str]:
    found = [getattr(r, CODE_ATTR, None) for r in caplog.records]
    return [code for code in found if code is not None]


def _model_file(folder: Path, data: bytes | None = None) -> Path:
    path = folder / _NAME
    path.write_bytes(safetensors_bytes() if data is None else data)
    return path


def _padded(header_bytes: int) -> bytes:
    """A Safetensors file whose header is *header_bytes* long (a valid
    table, padded with spaces as the format allows)."""
    table = {"t": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}}
    header = json.dumps(table).encode().ljust(header_bytes)
    return struct.pack("<Q", len(header)) + header + b"\0" * 4


def _meta(**fields: object) -> AiModelMetadata:
    info = AiModelFormatInfo(model_format=AiModelFormat.SAFETENSORS)
    return AiModelMetadata(format_info=info, **fields)  # type: ignore[arg-type]


def _reading(
    monkeypatch: pytest.MonkeyPatch, result: object, *said: tuple[Cap, str]
) -> None:
    """Have the reader return *result* (raise it, an exception), having
    warned over each cap of *said* on its own logger first."""

    def read(path: Path, **_: object) -> object:
        for cap, did in said:
            warn_over_cap(_READER_LOG, cap, str(path), did)
        if isinstance(result, Exception):
            raise result
        return result

    reader = mock.create_autospec(read_ai_model, side_effect=read)
    monkeypatch.setattr(_model_file_read, "read_ai_model", reader)


# -- refused: a limit on the whole model ------------------------------------


@pytest.mark.parametrize(
    ("over", "expected", "codes"),
    [
        (0, [], []),
        (
            1,
            _outcome(
                "refused",
                _MODEL,
                f"Safetensors header, byte limit {MAX_SAFETENSORS_HEADER_BYTES}",
            ),
            ["over-cap/reader-model-limit"],
        ),
    ],
    ids=["at-limit", "one-over"],
)
def test_a_header_over_the_reader_s_limit_is_refused_with_the_limit(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    over: int,
    expected: list[SourceOutcome],
    codes: list[str],
) -> None:
    """The real reader and the real limit: a header of exactly the limit
    is read and records nothing."""
    path = _model_file(tmp_path, _padded(MAX_SAFETENSORS_HEADER_BYTES + over))
    with caplog.at_level(logging.WARNING):
        model = read_model_file(path)
    assert model.source_outcome == expected
    assert _codes(caplog) == codes
    assert bool(model.raw_metadata or model.parameter_count) is not over


def test_the_extract_limit_and_a_reader_s_limit_are_told_apart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Both are a ``ModelOverCap`` raised inside one read: the cap's
    setting picks the reason, and only a fixed limit needs a ``Note``
    (the run record holds the extract limit's value)."""
    path = _model_file(tmp_path)
    found = []
    for setting in ("model_extract_size", None):
        cap = Cap(10, "byte", "max-model-extract-bytes", setting=setting)
        _reading(monkeypatch, ModelOverCap(cap, member="data.pkl"))
        with caplog.at_level(logging.WARNING):
            found += read_model_file(path, shown=_NAME).source_outcome
    assert found == [
        *_outcome("refused", "over-model-extract-size"),
        *_outcome("refused", _MODEL, "max model extract bytes, byte limit 10"),
    ]
    assert _codes(caplog) == ["over-cap/model-extract-size", "over-cap/" + _MODEL[5:]]
    # The member is named after the file (a shown name: no drive colon).
    start = f"FORMAT=safetensors FILE={_NAME}:data.pkl: larger than the 10-byte "
    assert all(r.getMessage().startswith(start) for r in caplog.records)


def test_a_refusal_in_a_wheel_names_the_member_and_the_wheel(tmp_path: Path) -> None:
    data = _padded(MAX_SAFETENSORS_HEADER_BYTES + 1)
    wheel = write_model_wheel(tmp_path, {_MEMBER: data}, tags=("py3-none-any",))
    models = scan_wheel_for_ai_models(
        wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=1 << 26
    )
    assert len(models) == 1
    model = models[0]
    assert [outcome_string(found) for found in model.source_outcome] == [
        f"Source: {_MEMBER} | Kind: artifact-content | Container: {_WHEEL} | "
        f"Outcome: refused | Reason: {_MODEL} | Reason-Class: limit | "
        f"Note: Safetensors header, "
        f"byte limit {MAX_SAFETENSORS_HEADER_BYTES}"
    ]


# -- partial: a limit on one field or part -----------------------------------


@pytest.mark.parametrize(
    ("length", "expected"),
    [
        (MAX_MODEL_NAME_CHARS, []),
        (MAX_MODEL_NAME_CHARS + 1, _outcome("partial", _FIELD, _NAME_NOTE)),
    ],
    ids=["at-limit", "one-over"],
)
def test_a_name_cut_records_the_file_partial(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    length: int,
    expected: list[SourceOutcome],
) -> None:
    _reading(monkeypatch, _meta(name="n" * length))
    with caplog.at_level(logging.WARNING):
        model = read_model_file(_model_file(tmp_path))
    assert model.source_outcome == expected
    assert _codes(caplog) == ["over-cap/reader-field-limit"] * len(expected)


@pytest.mark.parametrize("over", [0, 1], ids=["at-limit", "one-over"])
def test_a_list_cut_is_partial_and_marks_its_claim_cut(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, over: int
) -> None:
    """``inputs`` over the limit: the record, and ``cut`` on the claim the
    list keeps; a map cut (``properties``) keeps no claim to mark."""
    claim = ClaimText("Source: m | Method: read")
    count = MAX_MODEL_ENTRIES + over
    meta = _meta(
        inputs=[{"name": str(n)} for n in range(count)],
        properties={str(n): "v" for n in range(count)},
        provenance={"input": claim, "output": claim},
    )
    _reading(monkeypatch, meta)
    model = read_model_file(_model_file(tmp_path))
    assert model.source_outcome == (
        _outcome("partial", _FIELD, _ENTRIES_NOTE) if over else []
    )
    assert len(model.inputs) == len(model.properties) == MAX_MODEL_ENTRIES
    changed = model.provenance["input"]
    assert changed == (claim + " | Change: cut" if over else claim)
    assert model.provenance["output"] is claim  # its list was not cut


def test_several_limits_in_one_file_make_one_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """One record a file: each limit once, in the order reached (the
    reader's, then the shared cut's), a repeat folded; a wheel's member is
    named in its wheel."""
    label = Cap(8, "byte", "label")
    string = Cap(3, "item", "GGUF-string")
    meta = _meta(name="n" * (MAX_MODEL_NAME_CHARS + 1))
    said = ((label, "no label recorded"), (string, "skipped"), (label, "again"))
    _reading(monkeypatch, meta, *said)
    wheel = write_model_wheel(
        tmp_path, {_MEMBER: safetensors_bytes()}, tags=("py3-none-any",)
    )
    with caplog.at_level(logging.WARNING):
        models = scan_wheel_for_ai_models(
            wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=1 << 20
        )
    assert len(models) == 1
    model = models[0]
    note = f"label, byte limit 8; GGUF string, item limit 3; {_NAME_NOTE}"
    assert model.source_outcome == _outcome("partial", _FIELD, note, _MEMBER, _WHEEL)
    assert _codes(caplog) == ["over-cap/reader-field-limit"] * 4


def test_a_cap_of_another_setting_is_no_reader_s_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Only A fails of "a cap was reached and it is a reader's": a cap a
    setting of its own stands for is said under that setting and records
    no ``partial`` (only B fails: the tests of a file read whole)."""
    cap = Cap(
        4,
        "byte",
        "max-model-extract-bytes",
        model_format="safetensors",
        setting="model_extract_size",
    )
    _reading(monkeypatch, _meta(), (cap, "skipped"))
    with caplog.at_level(logging.WARNING):
        model = read_model_file(_model_file(tmp_path))
    assert model.source_outcome == []
    assert _codes(caplog) == ["over-cap/model-extract-size"]


def test_a_limit_reached_before_a_failure_is_still_said(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The read failed after a limit: the limit's line is relayed, the one
    record is the failure's."""
    said = (Cap(8, "byte", "label"), "no label recorded")
    _reading(monkeypatch, ValueError("broken"), said)
    with caplog.at_level(logging.WARNING):
        model = read_model_file(_model_file(tmp_path))
    assert model.source_outcome == _outcome("failed", "source-malformed")
    assert _codes(caplog) == ["over-cap/reader-field-limit", "model-unreadable"]


def test_a_line_of_another_family_that_cut_a_value_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """HDF5's raw ``model_config`` cut is said in the line of the problem
    it has (``model-field-unreadable``), not an ``over-cap`` one: the line
    carries its limit, so the file is ``partial`` all the same."""
    problem = ConfigProblem("model_config", "is not valid JSON", ("name",))

    def read(path: Path, **_: object) -> AiModelMetadata:
        raw = "x" * (RAW_CONFIG_CHARS + 1)
        log_model_config_problem(problem, raw, True, AiModelFormat.HDF5, str(path))
        return _meta()

    reader = mock.create_autospec(read_ai_model, side_effect=read)
    monkeypatch.setattr(_model_file_read, "read_ai_model", reader)
    with caplog.at_level(logging.WARNING):
        model = read_model_file(_model_file(tmp_path))
    note = f"raw model config, character limit {RAW_CONFIG_CHARS}"
    assert model.source_outcome == _outcome("partial", _FIELD, note)
    assert _codes(caplog) == ["model-field-unreadable"]


# -- failed -------------------------------------------------------------------


def _raised_from(error: Exception, cause: Exception) -> Exception:
    error.__cause__ = cause
    return error


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (ValueError("broken"), "source-malformed"),
        (UnsupportedVersion("v9"), "format-unsupported"),
        (
            _raised_from(ValueError("outer"), UnsupportedVersion("v9")),
            "format-unsupported",
        ),
        (OSError(5, "Input/output error"), "file-unreadable"),
        (OSError("Unable to open file (truncated)"), "source-malformed"),
    ],
    ids=["broken", "version", "version-cause", "os-error", "library-os-error"],
)
def test_a_failed_read_records_why(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
    reason: str,
) -> None:
    _reading(monkeypatch, error)
    with caplog.at_level(logging.WARNING):
        model = read_model_file(_model_file(tmp_path))
    assert model.source_outcome == _outcome("failed", reason)
    assert model.raw_metadata == {}
    assert len(caplog.records) == 1  # one line a failure, as before


def test_a_truncated_file_is_malformed_by_the_real_reader(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The header says more bytes than the file holds."""
    data = safetensors_bytes()[:-2]
    with caplog.at_level(logging.WARNING):
        model = read_model_file(_model_file(tmp_path, data))
    assert model.source_outcome == _outcome("failed", "source-malformed")
    assert _codes(caplog) == ["model-unreadable"]
