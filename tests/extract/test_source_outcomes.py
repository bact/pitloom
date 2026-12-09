# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The rules of a model file's source outcome, one by one: the ``Note``
of a limit, the reason of a failure by what was raised.

See also: tests/extract/scanner/test_scanner_limit_outcomes.py (through
the scanner, with real files).
"""

from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.claim import Outcome, SourceOutcome, SourceRef
from pitloom.core.optional_libraries import Requirement, import_failed, missing
from pitloom.extract._source_outcomes import (
    failed,
    failure_of,
    library_missing,
    limit_note,
    record_partial,
    refused,
)
from pitloom.extract.ai_model.formats import UnsupportedVersion
from pitloom.extract.ai_model.limits import (
    ModelLimitExceeded,
    ModelOverCap,
    ScanBudgetExceeded,
    field_cap,
)
from pitloom.extract.scanner import ModelCandidate
from pitloom.messages.files import Cap

_GGUF = AiModelFormat.GGUF
_REQUIREMENT = Requirement("gguf", "gguf")


def _candidate(note: str | None = None) -> ModelCandidate:
    return ModelCandidate(
        distribution_path="pkg/m.gguf",
        physical_path="src/pkg/m.gguf",
        sniff=lambda: b"",
        materialize=lambda: nullcontext(Path("m.gguf")),
        source_label="pkg/m.gguf",
        container="w.whl",
        container_note=note,
    )


def _record(outcome: Outcome, reason: str, note: str | None) -> list[SourceOutcome]:
    source = SourceRef(label="pkg/m.gguf", kind="artifact-content", container="w.whl")
    return [SourceOutcome(source=source, outcome=outcome, reason=reason, note=note)]


@pytest.mark.parametrize(
    ("cap", "note"),
    [
        (Cap(16, "byte", "Safetensors-header"), "Safetensors header, limit 16 B"),
        (Cap(1000, "entry", "per-field"), "per field, limit 1000 entries"),
        (Cap(256, "character", "name"), "name, limit 256 characters"),
        (Cap(1, "element", "parameter-count"), "parameter count, limit 1 elements"),
    ],
    ids=["byte", "entry", "character", "other"],
)
def test_a_limit_s_note_says_what_it_is_on_and_its_value(cap: Cap, note: str) -> None:
    assert limit_note(cap) == note


def test_a_refusal_joins_the_container_s_note_and_the_limit_s() -> None:
    """A fixed limit's ``Note`` comes after the note the container's name
    left; a setting that holds its value adds none."""
    candidate = _candidate("wheel name cut")
    reader = ModelOverCap(Cap(9, "byte", "GGUF-header")).cap
    extract = Cap(9, "byte", "max-model-extract-bytes", setting="model_extract_size")
    assert reader.setting == "reader_model_limit"
    assert refused(_GGUF, candidate, reader).source_outcome == _record(
        "refused", "over-reader-model-limit", "wheel name cut; GGUF header, limit 9 B"
    )
    assert refused(_GGUF, candidate, extract).source_outcome == _record(
        "refused", "over-model-extract-size", "wheel name cut"
    )


def test_partial_is_recorded_once_and_only_with_a_limit() -> None:
    meta = AiModelMetadata()
    record_partial(meta, _candidate(), [])
    assert not meta.source_outcome
    caps = [Cap(8, "byte", "label"), Cap(3, "item", "x"), Cap(8, "byte", "label")]
    record_partial(meta, _candidate(), caps)
    assert meta.source_outcome == _record(
        "partial", "over-reader-field-limit", "label, limit 8 B; x, limit 3 items"
    )


def test_a_field_cap_keeps_a_setting_of_its_own() -> None:
    bare = Cap(8, "byte", "label")
    own = Cap(8, "byte", "max-model-extract-bytes", setting="model_extract_size")
    assert field_cap(bare, "gguf").setting == "reader_field_limit"
    assert field_cap(own, "gguf").setting == "model_extract_size"
    assert field_cap(bare, "gguf").model_format == "gguf"


def _cycle() -> Exception:
    first, second = ValueError("a"), ValueError("b")
    first.__cause__, second.__cause__ = second, first
    return first


_NOT_THERE = ModuleNotFoundError("No module named 'gguf'", name="gguf")
_BROKEN = ModuleNotFoundError("No module named 'numpy'", name="numpy")


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (ScanBudgetExceeded(), None),
        (ModelLimitExceeded("x", fault="source-malformed"), ("source-malformed", None)),
        (
            ModelLimitExceeded("x", fault="tool-incompatible", tool="zipfile"),
            ("tool-incompatible", "zipfile"),
        ),
        (missing(_REQUIREMENT), ("tool-missing", None)),
        (import_failed(_REQUIREMENT, _BROKEN), ("tool-incompatible", "gguf")),
        (_NOT_THERE, ("tool-missing", None)),
        (_BROKEN, ("tool-incompatible", "gguf")),
        (ImportError("DLL load failed"), ("tool-incompatible", "gguf")),
        (PermissionError(13, "denied"), ("file-unreadable", None)),
        (OSError("bad object header"), ("source-malformed", None)),
        (UnsupportedVersion("v9"), ("format-unsupported", None)),
        (_cycle(), ("source-malformed", None)),
        (KeyError("k"), ("source-malformed", None)),
    ],
    ids=[
        "budget",
        "raise-site",
        "raise-site-tool",
        "coded-missing",
        "coded-unusable",
        "bare-missing",
        "bare-broken",
        "bare-import",
        "os-error",
        "os-error-no-errno",
        "version",
        "cause-cycle",
        "other",
    ],
)
def test_the_reason_of_a_failure(
    error: Exception, expected: tuple[str, str | None] | None
) -> None:
    assert failure_of(error, _GGUF) == expected


def test_an_import_error_of_a_format_with_no_library_is_a_broken_file() -> None:
    """Only B fails of "an import error and a format that needs a
    library": the reader of a format that needs none raised it."""
    assert failure_of(ImportError("x"), AiModelFormat.KERAS) == (
        "source-malformed",
        None,
    )


def test_a_library_is_missing_by_its_code_or_by_the_bare_error() -> None:
    assert library_missing(_GGUF, missing(_REQUIREMENT)) is True
    assert library_missing(_GGUF, import_failed(_REQUIREMENT, _BROKEN)) is False
    assert library_missing(_GGUF, _NOT_THERE) is True
    assert library_missing(_GGUF, _BROKEN) is False


def test_a_failure_with_no_reason_ruled_records_none() -> None:
    assert not failed(_GGUF, _candidate(), ScanBudgetExceeded()).source_outcome
    assert failed(_GGUF, _candidate(), ValueError("x")).source_outcome == _record(
        "failed", "source-malformed", None
    )
    unusable = failed(_GGUF, _candidate("n"), ImportError("x")).source_outcome
    assert unusable == _record("failed", "tool-incompatible", "n; gguf")
