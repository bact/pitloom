# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a reader logs reaches stderr only through the scanner: under the
stable ``FORMAT=``/``FILE=`` prefix, escaped, and without the temporary
copy's path or name.

See also: :mod:`tests.extract.scanner.test_scanner` (the policy) and
:mod:`tests.extract.scanner.test_scanner_wheel_security` (the producer).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import contextlib
import io
import logging
import struct
import sys
import tempfile
import zipfile
from collections.abc import Callable
from pathlib import Path, PureWindowsPath
from typing import Any, cast
from unittest.mock import Mock, patch

import pytest

from pitloom.core.ai_metadata import AiModelFormat, AiModelMetadata
from pitloom.core.internal_error import InternalError
from pitloom.extract._reader_relay import restore_source_name
from pitloom.extract.ai_model import read_ai_model
from pitloom.extract.scan_candidates import ModelCandidate, UsageSource
from pitloom.extract.scanner import (
    attach_usage_references,
    discover_ai_models,
)
from pitloom.extract.scanner_wheel import scan_wheel_for_ai_models
from pitloom.logging_config import CODE_ATTR
from pitloom.messages import emit, trusted_message
from pitloom.messages.model_fields import FICKLING_PARSE_LINE, MODEL_FIELD_UNREADABLE
from pitloom.messages.models import LFS_POINTER_MALFORMED
from tests._wheel_models import write_model_wheel
from tests.extract.ai_model.gguf_builders import (
    STRING,
    UINT64,
    gguf_file,
    kv,
    string,
)
from tests.warning_helpers import logged_warnings

_READ = "pitloom.extract.scanner.read_ai_model"
_RELAY = "pitloom.extract.scanner.relay"
_PT = b"\x80\x02N."  # a raw-pickle body: the extension alone decides the format
_TMP_WIN = PureWindowsPath("C:/Users/x/AppData/Local/Temp/pitloom-model-scan-ab/0.pt")


def _candidate(
    materialized: Path, sniff: Mock | None = None, read_path: Path | None = None
) -> ModelCandidate:
    return ModelCandidate(
        distribution_path="demo/real.pt",
        physical_path="demo/real.pt",
        sniff=sniff or Mock(return_value=b""),
        materialize=lambda: contextlib.nullcontext(materialized),
        read_path=read_path,
    )


_SPELLINGS: dict[str, Callable[[Path], Exception]] = {
    "errno-repr": lambda p: OSError(2, "x", str(p)),
    "raw": lambda p: ValueError(f"cannot read {p}"),
    "posix": lambda p: ValueError(f"cannot read {p.as_posix()}"),
}


@pytest.mark.parametrize("spelling", _SPELLINGS)
def test_a_windows_style_temp_path_is_scrubbed_in_every_spelling(
    spelling: str, caplog: pytest.LogCaptureFixture
) -> None:
    """``str(OSError)`` doubles a Windows path's backslashes (its repr)."""
    path = cast(Path, _TMP_WIN)
    error = _SPELLINGS[spelling](path)
    assert "pitloom-model-scan" in str(error)  # not vacuous
    with patch(_READ, side_effect=error):
        discover_ai_models([_candidate(path, Mock(return_value=_PT))])
    (message,) = logged_warnings(caplog)
    assert "pitloom-model-scan" not in message
    assert "AppData" not in message
    assert "demo/real.pt" in message


# Evaluated at import on every platform: creating a symlink needs a privilege
# on Windows.
_SYMLINKS = sys.platform != "win32"


@pytest.mark.skipif(not _SYMLINKS, reason="symlinks need a privilege on Windows")
def test_a_path_quoted_in_its_resolved_spelling_leaves_no_residue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The path as given is the tail of its resolved spelling (as macOS's
    ``/var/...`` is of ``/private/var/...``), so the longer spelling must be
    replaced first, or the head of it stays in the message."""
    real = tmp_path / "real"
    (real / "rel").mkdir(parents=True)
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    monkeypatch.chdir(link)
    given = Path("rel") / "0.pt"
    resolved = given.resolve()
    assert str(resolved).endswith(str(given)) and resolved != given  # not vacuous
    error = ValueError(f"cannot read {resolved}")
    with patch(_READ, side_effect=error):
        found = discover_ai_models([_candidate(given, Mock(return_value=_PT))])
    assert len(found) == 1  # a confirmed model whose read failed: a stub
    (message,) = logged_warnings(caplog)
    assert message.endswith("failed to extract metadata; cannot read demo/real.pt")


def test_the_sniff_and_usage_branches_scrub_the_read_path(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A project file's read error names its absolute location (for
    ``--allow-build``, a temporary extraction directory)."""
    target = tmp_path / "pitloom-build-and-read-x" / "m.pt"
    denied = PermissionError(13, "Permission denied", str(target))
    candidate = _candidate(target, Mock(side_effect=denied), read_path=target)
    assert not discover_ai_models([candidate])
    messages = logged_warnings(caplog)
    assert len(messages) == 1
    assert "Permission denied" in messages[0]
    assert str(tmp_path) not in messages[0]
    assert "demo/real.pt" in messages[0]

    def _open() -> Any:
        raise denied

    source = UsageSource("demo/use.py", "demo/use.py", _open)
    caplog.clear()
    attach_usage_references([], [source])
    (message,) = logged_warnings(caplog)
    assert str(tmp_path) not in message
    assert "Permission denied" in message


@pytest.mark.uncoded_output(
    r"^WARNING: Failed to inspect x in Source: 0\.pt: a\\n::error::b$",
    r"^WARNING: FORMAT=pytorch FILE=demo/real\.pt: Failed to inspect x in Source: "
    r"real\.pt: a ::error::b$",
)
def test_reader_records_are_relogged_under_the_stable_prefix(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def reader(path: Path, **_kwargs: Any) -> Any:
        log = logging.getLogger("pitloom.extract.ai_model.pytorch")
        log.warning("Failed to inspect x in Source: %s: %s", path.name, "a\n::error::b")
        log.debug("read %s", path)
        raise ValueError("boom")

    with patch(_READ, reader):
        discover_ai_models(
            [_candidate(Path(tempfile.gettempdir()) / "0.pt", Mock(return_value=_PT))]
        )
    names = {r.name for r in caplog.records}
    assert names == {"pitloom.extract.scanner"}  # nothing under a reader's name
    relayed, failed = logged_warnings(caplog)
    assert relayed.startswith("FORMAT=pytorch FILE=demo/real.pt: ")
    assert "Source: real.pt:" in relayed
    assert "0.pt" not in relayed
    assert "\n" not in relayed
    assert failed.startswith("FORMAT=pytorch FILE=demo/real.pt: failed to extract")


@pytest.mark.parametrize(
    ("physical", "written"),
    [("demo/m\x1b[31m.pt", "'demo/m\\x1b[31m.pt'"), ("demo/a  b.pt", "demo/a  b.pt")],
    ids=["control", "space-run"],
)
def test_a_relayed_error_naming_the_copy_names_the_model_as_file_does(
    physical: str, written: str, caplog: pytest.LogCaptureFixture
) -> None:
    """The copy's path in a coded record's error text is replaced by the
    model's path as ``FILE=`` writes it, after the text is made one line: the
    line stays the reader's line, keeps its code, and the scan goes on."""
    copy = Path(tempfile.gettempdir()) / "pitloom-model-scan-ab" / "0.pt"

    def reader(path: Path, **_kwargs: Any) -> Any:
        log = logging.getLogger("pitloom.extract.ai_model.pytorch")
        error = f"cannot open {path}"
        emit(
            log,
            MODEL_FIELD_UNREADABLE,
            logging.WARNING,
            line=FICKLING_PARSE_LINE,
            error=error,
            fields=("type_of_model",),
        )
        return AiModelMetadata()

    candidate = ModelCandidate(
        distribution_path="demo/m.pt",
        physical_path=physical,
        sniff=Mock(return_value=_PT),
        materialize=lambda: contextlib.nullcontext(copy),
        read_path=None,
    )
    with patch(_READ, reader):
        assert len(discover_ai_models([candidate])) == 1
    (line,) = _printed(caplog)
    assert line == (
        f"WARNING: FORMAT=pytorch FILE={written}: fickling failed to parse pickle "
        f"bytes: cannot open {written} | Field(s) affected (skipped): "
        "type_of_model [model-field-unreadable]"
    )
    assert trusted_message(line) is not None


@pytest.mark.uncoded_output(
    r"^WARNING: plain$", r"^WARNING: FORMAT=pytorch FILE=demo/real\.pt: plain$"
)
def test_a_reader_records_code_is_kept_when_relogged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def reader(path: Path, **_kwargs: Any) -> Any:
        log = logging.getLogger("pitloom.extract.ai_model.pytorch")
        for _ in range(2):  # the repeat is DEBUG: its code is not relayed
            emit(log, LFS_POINTER_MALFORMED, logging.WARNING, file=path.name, once="r")
        log.warning("plain")
        raise ValueError("boom")

    with patch(_READ, reader), caplog.at_level(logging.DEBUG, logger="pitloom"):
        discover_ai_models(
            [_candidate(Path(tempfile.gettempdir()) / "0.pt", Mock(return_value=_PT))]
        )
    relayed = [
        (r.name, r.levelno, getattr(r, CODE_ATTR, None))
        for r in caplog.records
        if r.name == "pitloom.extract.scanner" and "Discovered" not in r.getMessage()
    ]
    scanner = "pitloom.extract.scanner"
    assert relayed == [
        (scanner, logging.WARNING, "lfs-pointer-malformed"),
        (scanner, logging.DEBUG, None),
        (scanner, logging.WARNING, None),
        (scanner, logging.WARNING, "model-unreadable"),  # the read that failed
    ]


@pytest.mark.parametrize(
    ("member", "magic", "error", "code", "tail"),
    [
        (
            "demo/real.pt",
            _PT,
            ImportError("gone"),
            "model-unreadable",
            "failed to extract metadata; gone",
        ),
        (
            "demo/real.gguf",
            b"GGUF",
            ModuleNotFoundError("No module named 'gguf'", name="gguf"),
            "library-missing",
            "required library not installed; install pitloom[gguf]",
        ),
        (
            "demo/real.gguf",
            b"GGUF",
            ImportError("gone"),
            "library-unusable",
            "required library failed to import: gone; reinstall pitloom[gguf]",
        ),
    ],
    ids=["no-library-needed", "library-needed", "library-broken"],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_an_import_error_is_a_missing_library_only_for_a_format_needing_one(
    member: str,
    magic: bytes,
    error: ImportError,
    code: str,
    tail: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """PyTorch reads through the standard library: its import error is the
    reader's own failure; GGUF's names the extra that installs ``gguf``, or
    reinstalls it when ``gguf`` is there but fails to import (a bare import
    error, as the NumPy reader's own import raises)."""
    candidate = ModelCandidate(
        distribution_path=member,
        physical_path=member,
        sniff=Mock(return_value=magic),
        materialize=lambda: contextlib.nullcontext(
            Path(tempfile.gettempdir()) / "0.bin"
        ),
    )
    with (
        patch(_READ, side_effect=error),
        patch("pitloom.extract.scanner.require_library"),
    ):
        models = discover_ai_models([candidate])
    assert len(models) == 1 and not models[0].provenance  # one stub
    (record,) = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert getattr(record, CODE_ATTR) == code
    assert record.getMessage().endswith(f"FILE={member}: {tail}")


def test_a_reader_debug_record_is_relogged_scrubbed_and_unprefixed(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def reader(path: Path, **_kwargs: Any) -> Any:
        logging.getLogger("pitloom.extract.ai_model.pytorch").debug("read %s", path)
        raise ValueError("boom")

    for name in ("pitloom.extract.ai_model", "pitloom.extract.scanner"):
        caplog.set_level(logging.DEBUG, logger=name)
    copy = Path(tempfile.gettempdir()) / "0.pt"
    with patch(_READ, reader):
        discover_ai_models([_candidate(copy, Mock(return_value=_PT))])
    (record,) = [
        r
        for r in caplog.records
        if r.levelno == logging.DEBUG and r.name == "pitloom.extract.scanner"
    ]
    assert record.getMessage() == "read demo/real.pt"


def test_source_name_is_restored_by_exact_prefix_only() -> None:
    meta = AiModelMetadata(
        provenance={
            "a": "Source: 0.pt",
            "b": "Source: 0.pt | more",
            "c": "Source: 0.pt2",
            "d": "unrelated",
        }
    )
    restore_source_name(meta, Path("0.pt"), "real.pt")
    assert meta.provenance == {
        "a": "Source: real.pt",
        "b": "Source: real.pt | more",
        "c": "Source: 0.pt2",
        "d": "unrelated",
    }


def _hostile_zip(
    members: dict[str, bytes], patch_member: Callable[[bytearray], None]
) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, content in members.items():
            zf.writestr(name, content)
    data = bytearray(buf.getvalue())
    patch_member(data)
    return bytes(data)


def _bad_crc(data: bytearray) -> None:
    i = data.find(b"PK\x01\x02")
    data[i + 16 : i + 20] = b"\0\0\0\0"
    j = data.find(b"PK\x03\x04")
    data[j + 14 : j + 18] = b"\0\0\0\0"


def _encrypted(data: bytearray) -> None:
    data[data.find(b"PK\x01\x02") + 8] |= 1
    data[data.find(b"PK\x03\x04") + 6] |= 1


_EVIL = "a\n::error title=pwned::forged\nWARNING: fake"
_CASES = {
    "pt-bad-crc": ("demo/real-name.pt", {f"{_EVIL}/data.pkl": _PT}, _bad_crc),
    "pt-encrypted": ("demo/real-name.pt", {f"{_EVIL}/data.pkl": _PT}, _encrypted),
    "pt2-bad-json": (
        "demo/real-name.pt2",
        {
            f"{_EVIL}/models/model.json": b"{not json",
            f"{_EVIL}/archive_version": b"1",
            f"{_EVIL}/data/x": b"1",
        },
        lambda data: None,
    ),
}


@pytest.mark.parametrize("case", _CASES)
def test_hostile_member_names_forge_no_line_through_any_reader(
    case: str, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    name, members, patch_member = _CASES[case]
    model = _hostile_zip(members, patch_member)
    wheel = write_model_wheel(tmp_path, {name: model})
    scan_wheel_for_ai_models(
        wheel,
        scan_usage=False,
        usage_hint=lambda: False,
        max_bytes=10**7,
        trust=True,  # a .pt is gated in a wheel otherwise
    )
    messages = logged_warnings(caplog)
    assert messages  # not vacuous: a reader did warn
    for message in messages:
        assert message.startswith("FORMAT="), message
        assert f"FILE={name}: " in message
        assert "\n" not in message and "\r" not in message
    assert "0.pt" not in " ".join(messages)


def test_a_reader_called_directly_escapes_member_names(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``read_ai_model`` called with no scanner relaying its records: the
    readers themselves escape what they quote."""
    path = tmp_path / "m.pt"
    path.write_bytes(_hostile_zip({f"{_EVIL}/data.pkl": _PT}, _bad_crc))
    read_ai_model(path, model_format=AiModelFormat.PYTORCH)
    (message,) = logged_warnings(caplog)
    assert "\n" not in message
    assert path.name in message


# A GGUF file whose one numbered dataset entry states a URL that is none:
# the dataset value check, not the GGUF reader, says so, naming the file.
_GGUF_BAD_URL = gguf_file(
    0,
    3,
    kv(b"general.dataset.count", UINT64, struct.pack("<Q", 1))
    + kv(b"general.dataset.0.name", STRING, string("corpus"))
    + kv(b"general.dataset.0.repo_url", STRING, string("not a url")),
)
_BAD_URL_LINE = (
    "WARNING: dataset metadata: SOURCE='demo/m.gguf' "
    "FIELD=general.dataset.0.repo_url: not a URL; skipped [dataset-field-invalid]"
)


def _printed(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        f"{r.levelname}: {r.getMessage()} [{getattr(r, CODE_ATTR, None)}]"
        for r in caplog.records
        if r.levelno >= logging.WARNING
    ]


def test_a_wheel_model_s_dataset_line_names_its_path_not_the_copy(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The reader reads a copy named ``0.gguf``: the line names the model
    in the wheel, keeps its code, and is said by the scanner."""
    wheel = write_model_wheel(tmp_path, {"demo/m.gguf": _GGUF_BAD_URL})
    scan_wheel_for_ai_models(
        wheel, scan_usage=False, usage_hint=lambda: False, max_bytes=10**7, trust=True
    )
    assert _printed(caplog) == [_BAD_URL_LINE]
    assert trusted_message(_BAD_URL_LINE) is not None
    (record,) = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert record.name == "pitloom.extract.scanner"


def test_a_project_model_s_dataset_line_names_its_path(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Read in place (no copy): the path in the project, not the bare name."""
    model = tmp_path / "m.gguf"
    model.write_bytes(_GGUF_BAD_URL)
    candidate = ModelCandidate(
        distribution_path="demo/m.gguf",
        physical_path="demo/m.gguf",
        sniff=Mock(return_value=_GGUF_BAD_URL[:64]),
        materialize=lambda: contextlib.nullcontext(model),
        read_path=model,
    )
    discover_ai_models([candidate])
    assert _printed(caplog) == [_BAD_URL_LINE]


@pytest.mark.uncoded_output(r"^WARNING: x$")
def test_an_internal_error_in_the_relay_is_not_a_failed_read(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Raised to the caller, not said as ``model-unreadable``."""

    def reader(_path: Path, **_kwargs: Any) -> Any:
        logging.getLogger("pitloom.extract.ai_model.pytorch").warning("x")
        return AiModelMetadata()

    with (
        patch(_READ, reader),
        patch(_RELAY, side_effect=InternalError("relay")),
        pytest.raises(InternalError, match="relay"),
    ):
        discover_ai_models(
            [_candidate(Path(tempfile.gettempdir()) / "0.pt", Mock(return_value=_PT))]
        )
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]
