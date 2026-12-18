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

import errno
import json
import struct
import zipfile
from collections.abc import Callable
from contextlib import nullcontext
from pathlib import Path

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.claim import ClaimText, Outcome, SourceOutcome, SourceRef
from pitloom.core.model_parameters import PARAMETER_COUNT_PROVENANCE_KEY
from pitloom.core.optional_libraries import Requirement, import_failed, missing
from pitloom.extract._source_outcomes import (
    failed,
    failure_of,
    library_missing,
    record_partial,
    record_uncounted,
    refused,
)
from pitloom.extract.ai_model import gguf as gguf_reader
from pitloom.extract.ai_model import safetensors as safetensors_reader
from pitloom.extract.ai_model.formats import UnsupportedVersion
from pitloom.extract.ai_model.limits import (
    ModelLimitExceeded,
    ModelOverCap,
    ScanBudgetExceeded,
    field_cap,
)
from pitloom.extract.scan_candidates import ModelCandidate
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
        (Cap(16, "byte", "Safetensors-header"), "Safetensors header, byte limit 16"),
        (Cap(1000, "entry", "per-field"), "per field, entry limit 1000"),
        (Cap(256, "character", "name"), "name, character limit 256"),
        (Cap(1, "element", "parameter-count"), "parameter count, element limit 1"),
        (Cap(1, "dataset", "GGUF-datasets"), "GGUF datasets, dataset limit 1"),
        (Cap(120, "unit", "GGUF-header"), "GGUF header, unit limit 120"),
    ],
    ids=["byte", "entry", "character", "one", "one-dataset", "unit"],
)
def test_a_limit_s_note_says_what_it_is_on_its_unit_and_value(
    cap: Cap, note: str
) -> None:
    """What the limit is on, its unit singular (no plural to agree with the
    value, 1 or more), then the value."""
    assert cap.note == note


def test_a_refusal_joins_the_container_s_note_and_the_limit_s() -> None:
    """A fixed limit's ``Note`` comes after the note the container's name
    left; a setting that holds its value adds none."""
    candidate = _candidate("wheel name cut")
    reader = ModelOverCap(Cap(9, "byte", "GGUF-header")).cap
    extract = Cap(9, "byte", "max-model-extract-bytes", setting="model_extract_size")
    assert reader.setting == "reader_model_limit"
    assert refused(_GGUF, candidate, reader).source_outcome == _record(
        "refused",
        "over-reader-model-limit",
        "wheel name cut; GGUF header, byte limit 9",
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
        "partial", "over-reader-field-limit", "label, byte limit 8; x, item limit 3"
    )


@pytest.mark.parametrize(
    ("claim", "expected"),
    [
        ("Basis: not-measured | Reason: weights-undecoded | Note: n", True),
        ("Basis: not-measured | Reason: format-unsupported | Note: n", True),
        ("Basis: not-measured | Reason: over-reader-field-limit | Note: n", False),
        ("Basis: measured | Reason: weights-undecoded | Note: n", False),
        (None, False),
    ],
    ids=["undecoded", "unsupported", "other-reason", "measured", "no-claim"],
)
def test_a_count_not_made_for_a_part_left_uncounted_is_partial(
    claim: str | None, expected: bool
) -> None:
    meta = AiModelMetadata()
    if claim is not None:
        meta.provenance[PARAMETER_COUNT_PROVENANCE_KEY] = ClaimText(
            "Source: m.gguf | Kind: artifact-content | Location: /x"
            " | Asserter: sbom-tool | Method: derived"
            f" | Technique: tensor-element-sum | {claim}"
        )
    record_uncounted(meta, _candidate())
    reason = claim.split("Reason: ")[1].split(" |")[0] if claim else ""
    assert meta.source_outcome == (_record("partial", reason, "n") if expected else [])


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


def _wrapped(cause: Exception, *, chained: bool = True) -> ValueError:
    """*cause* wrapped as a reader re-raises it: ``raise ValueError(...)
    from`` it (``__cause__``), or (``chained=False``) a ``raise`` while
    handling it (``__context__`` only)."""
    wrapper = ValueError(f"Failed to read: {cause}")
    if chained:
        wrapper.__cause__ = cause
    else:
        wrapper.__context__ = cause
    return wrapper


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
        (_wrapped(PermissionError(errno.EACCES, "denied")), ("file-unreadable", None)),
        (_wrapped(_wrapped(OSError(errno.EIO, "I/O"))), ("file-unreadable", None)),
        (_wrapped(OSError("truncated file")), ("source-malformed", None)),
        (_wrapped(EOFError("short read")), ("source-malformed", None)),
        (_wrapped(struct.error("unpack")), ("source-malformed", None)),
        (_wrapped(zipfile.BadZipFile("bad")), ("source-malformed", None)),
        (_wrapped(json.JSONDecodeError("x", "{", 0)), ("source-malformed", None)),
        (
            _wrapped(PermissionError(errno.EACCES, "denied"), chained=False),
            ("source-malformed", None),
        ),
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
        "wrapped-permission",
        "wrapped-twice-io",
        "wrapped-no-errno",
        "wrapped-eof",
        "wrapped-struct",
        "wrapped-bad-zip",
        "wrapped-json",
        "context-only",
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


def _gguf(path: Path, error: OSError, monkeypatch: pytest.MonkeyPatch) -> None:
    def load(*_args: object) -> None:
        raise error

    monkeypatch.setattr(gguf_reader, "load_gguf_header", load)
    gguf_reader.read_gguf(path)


def _safetensors(path: Path, error: OSError, monkeypatch: pytest.MonkeyPatch) -> None:
    def check(_path: Path) -> None:
        raise error

    monkeypatch.setattr(safetensors_reader, "_check_header_length", check)
    safetensors_reader.read_safetensors(path)


@pytest.mark.parametrize(
    ("fmt", "read"),
    [(AiModelFormat.GGUF, _gguf), (AiModelFormat.SAFETENSORS, _safetensors)],
    ids=["gguf", "safetensors"],
)
@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (PermissionError(errno.EACCES, "Permission denied"), "file-unreadable"),
        (OSError("unable to open file (bad signature)"), "source-malformed"),
    ],
    ids=["permission", "no-errno"],
)
def test_a_reader_s_wrapped_system_error_is_an_unreadable_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fmt: AiModelFormat,
    read: Callable[[Path, OSError, pytest.MonkeyPatch], None],
    error: OSError,
    reason: str,
) -> None:
    """The reader re-raises an error of its read as a ``ValueError`` from
    it: one with an ``errno`` is the system's (``file-unreadable``), one
    without a library's word for content it cannot read."""
    path = tmp_path / "m.bin"
    path.write_bytes(b"\x00" * 32)
    with pytest.raises(ValueError, match="Failed to read") as raised:
        read(path, error, monkeypatch)
    assert raised.value.__cause__ is error
    assert failure_of(raised.value, fmt) == (reason, None)
    record = failed(fmt, _candidate(), raised.value).source_outcome
    assert record == _record("failed", reason, None)
